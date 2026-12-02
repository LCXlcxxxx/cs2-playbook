/* pb-bridge.js — 本地直连层（I53）：「打开即用」的前端半边。
 *
 * 背景：双击 index.html 走 file://，浏览器的 File System Access API 每次重启都会
 * 让文件夹授权过期（pb-sync.js 的 rootPerm/fsStatus 在兜这件事）。本文件提供另一种
 * 工作方式——桌面快捷方式（一键启动.vbs）会在本机拉起 tools/pb_app.py，页面通过
 * http://127.0.0.1:<端口> 直接读写项目目录，零授权、零确认。
 *
 * 做法：用一个「虚拟目录句柄」模拟 File System Access API 的最小面（getDirectoryHandle /
 * getFileHandle / entries / getFile / createWritable / remove），把请求转发给本地服务。
 * 这样 pb-sync.js / pb-sortdesk.js / pb-editor.js 里 50 多处既有调用一行都不用改。
 *
 * 优先级：本层可用时（bridge 探测成功）rootDirHandle 直接指向虚拟根句柄、rootPerm="ready"，
 * 浏览器原生授权链路退居兜底（普通双击 index.html 时行为完全不变）。
 */
"use strict";

const PB_BRIDGE = {
  available: false,
  base: "",          // http://127.0.0.1:PORT
  token: "",
  root: "",          // 服务端报上来的项目目录名
  probing: false,
  lastError: "",
};

// 端口和令牌由启动器写进页面 URL 的 hash（#pb-bridge=PORT:TOKEN），页面只读不猜。
// 手动打开 index.html 时没有这个 hash → 本层保持不可用，走原生授权。
function bridgeParseHash() {
  const h = String(location.hash || "");
  const m = h.match(/pb-bridge=(\d+):([A-Za-z0-9_\-]+)/);
  if (!m) return null;
  return { port: Number(m[1]), token: m[2] };
}

async function bridgeFetch(path, opts = {}) {
  const url = `${PB_BRIDGE.base}${path}`;
  const headers = Object.assign({}, opts.headers || {});
  if (PB_BRIDGE.token) headers["X-PB-Token"] = PB_BRIDGE.token;
  const res = await fetch(url, { ...opts, headers });
  if (!res.ok) {
    let detail = "";
    try { detail = await res.text(); } catch { /* 忽略 */ }
    throw new Error(`bridge ${res.status} ${detail.slice(0, 120)}`);
  }
  return res;
}

// 探测：hash 里有端口就试一下 /api/ping；成功后置 ready。
async function bridgeProbe() {
  const cfg = bridgeParseHash();
  if (!cfg) { PB_BRIDGE.available = false; return false; }
  PB_BRIDGE.probing = true;
  PB_BRIDGE.base = `http://127.0.0.1:${cfg.port}`;
  PB_BRIDGE.token = cfg.token;
  try {
    const res = await bridgeFetch("/api/ping");
    const j = await res.json();
    if (!j || !j.ok) throw new Error("ping 返回异常");
    PB_BRIDGE.available = true;
    PB_BRIDGE.root = j.root || "";
    // 把 hash 里的令牌抹掉，避免截图/复制地址时泄漏（探测成功后不再需要）
    try { history.replaceState(null, "", location.pathname + location.search); } catch { /* file:// 可能不支持 */ }
    return true;
  } catch (err) {
    PB_BRIDGE.available = false;
    PB_BRIDGE.lastError = String(err?.message || err);
    return false;
  } finally {
    PB_BRIDGE.probing = false;
  }
}

/* ---------------- 虚拟目录句柄：模拟 File System Access API 最小面 ---------------- */

function bridgeJoinPath(parentPath, name) {
  return parentPath ? `${parentPath}/${name}` : String(name);
}

function bridgeEnc(rel) {
  return encodeURIComponent(rel).replace(/%2F/g, "/");   // 保留斜杠，便于服务端按段归一
}

/* 文件句柄 */
function bridgeFileHandle(relPath) {
  return {
    kind: "file",
    name: relPath.split("/").pop(),
    async getFile() {
      const res = await bridgeFetch(`/api/fs/read?path=${bridgeEnc(relPath)}`);
      const blob = await res.blob();
      const ctype = res.headers.get("Content-Type") || "application/octet-stream";
      // File 构造器带文件名，调用方（图片压缩/写盘）依赖它
      return new File([blob], relPath.split("/").pop(), { type: ctype.split(";")[0] });
    },
    async createWritable() {
      const chunks = [];
      return {
        async write(data) {
          if (data instanceof Blob) chunks.push(new Uint8Array(await data.arrayBuffer()));
          else if (data instanceof ArrayBuffer) chunks.push(new Uint8Array(data));
          else if (ArrayBuffer.isView(data)) chunks.push(new Uint8Array(data.buffer, data.byteOffset, data.byteLength));
          else chunks.push(new TextEncoder().encode(String(data)));
        },
        async close() {
          let total = 0;
          for (const c of chunks) total += c.byteLength;
          const body = new Uint8Array(total);
          let off = 0;
          for (const c of chunks) { body.set(c, off); off += c.byteLength; }
          await bridgeFetch(`/api/fs/write?path=${bridgeEnc(relPath)}`, {
            method: "POST",
            headers: { "Content-Type": "application/octet-stream" },
            body,
          });
        },
        async abort() { chunks.length = 0; },
      };
    },
    async remove() {
      await bridgeFetch(`/api/fs/remove?path=${bridgeEnc(relPath)}`, { method: "POST" });
    },
  };
}

/* 目录句柄 */
function bridgeDirHandle(relPath) {
  return {
    kind: "directory",
    name: relPath ? relPath.split("/").pop() : (PB_BRIDGE.root || ""),
    async getDirectoryHandle(name, opts = {}) {
      const child = bridgeJoinPath(relPath, name);
      if (opts.create) {
        await bridgeFetch(`/api/fs/mkdir?path=${bridgeEnc(child)}`, { method: "POST" });
        return bridgeDirHandle(child);
      }
      // 非 create：真实 API 在不存在时抛 NotFoundError，这里保持一致（调用方靠 try/catch 探测）
      const res = await bridgeFetch(`/api/fs/stat?path=${bridgeEnc(child)}`);
      const j = await res.json();
      if (!j.exists || j.kind !== "directory") throw new DOMException(`目录不存在：${child}`, "NotFoundError");
      return bridgeDirHandle(child);
    },
    async getFileHandle(name, opts = {}) {
      const child = bridgeJoinPath(relPath, name);
      if (!opts.create) {
        const res = await bridgeFetch(`/api/fs/stat?path=${bridgeEnc(child)}`);
        const j = await res.json();
        if (!j.exists || j.kind !== "file") throw new DOMException(`文件不存在：${child}`, "NotFoundError");
      }
      return bridgeFileHandle(child);
    },
    async removeEntry(name, opts = {}) {
      const child = bridgeJoinPath(relPath, name);
      await bridgeFetch(`/api/fs/remove?path=${bridgeEnc(child)}`, { method: "POST" });
    },
    // 既有代码大量使用 `for await (const [name, h] of dir.entries())`
    async *entries() {
      const res = await bridgeFetch(`/api/fs/list?path=${bridgeEnc(relPath)}`);
      const j = await res.json();
      for (const e of j.entries || []) {
        yield [e.name, e.kind === "directory"
          ? bridgeDirHandle(bridgeJoinPath(relPath, e.name))
          : bridgeFileHandle(bridgeJoinPath(relPath, e.name))];
      }
    },
  };
}

/* 探测成功后接管：把虚拟根挂到既有变量上，权限旗标直接置 ready。
   注意：pb-sync.js 声明 rootDirHandle / rootPerm 用的是顶层 let——同一全局作用域可赋值。 */
async function bridgeAttach() {
  if (!PB_BRIDGE.available) return false;
  rootDirHandle = bridgeDirHandle("");
  rootPerm = "ready";
  // 报点自动保存的对象是单个文件句柄；桥接模式下同样用虚拟句柄，writeCalloutsFileNow 无需改动
  fsHandle = bridgeFileHandle("data/callouts.json");
  fsStatus = "ready";
  try { refreshTopbarAuth(); } catch { /* boot 早期还没渲染顶栏 */ }
  try { refreshSyncBadge(); } catch { /* 同上 */ }
  return true;
}

// 顶栏状态徽标（I53）：本地直连时显示一颗绿点，鼠标悬停说明「已直连项目文件夹，无需授权」
function refreshBridgeBadge() {
  const box = document.getElementById("bridge-badge");
  if (!box) return;
  if (PB_BRIDGE.available) {
    box.hidden = false;
    box.textContent = "⚡ 本地直连";
    box.title = `已直连项目文件夹${PB_BRIDGE.root ? "：" + PB_BRIDGE.root : ""}——保存直接写回磁盘，无需任何授权`;
    box.classList.add("on");
  } else {
    box.hidden = true;
  }
}

// 启动时尝试接入；返回是否成功（app.js 的 boot 会用）
async function bridgeBoot() {
  const ok = await bridgeProbe();
  if (ok) {
    await bridgeAttach();
    refreshBridgeBadge();
  }
  return ok;
}
