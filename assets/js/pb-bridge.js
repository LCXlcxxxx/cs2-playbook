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
  hbTimer: null,     // 心跳定时器（防止用户没关窗、服务却因空闲超时退出）
  hbFails: 0,
};

// 端口/令牌来源（优先级）：地址栏 hash（启动器写入）→ 本浏览器存储（F5/刷新复用）
const PB_BRIDGE_CFG_KEY = "pb-bridge-cfg";

// 端口和令牌由启动器写进页面 URL 的 hash（#pb-bridge=PORT:TOKEN），页面只读不猜。
// 手动打开 index.html 时没有这个 hash → 本层保持不可用，走原生授权。
function bridgeParseHash() {
  const h = String(location.hash || "");
  const m = h.match(/pb-bridge=(\d+):([A-Za-z0-9_\-]+)/);
  if (!m) return null;
  return { port: Number(m[1]), token: m[2] };
}

// 把端口/令牌记在本浏览器：F5、Ctrl+R、同会话重新打开 index.html 都能直接复用，
// 不必回退到浏览器授权。令牌每次启动都会换，旧值失效会在探测时被清掉。
function bridgeLoadCfg() {
  try {
    const raw = localStorage.getItem(PB_BRIDGE_CFG_KEY);
    if (!raw) return null;
    const j = JSON.parse(raw);
    if (!j || !j.port || !j.token) return null;
    return { port: Number(j.port), token: String(j.token) };
  } catch { return null; }
}
function bridgeSaveCfg(port, token) {
  try { localStorage.setItem(PB_BRIDGE_CFG_KEY, JSON.stringify({ port, token })); } catch { /* 隐私模式等忽略 */ }
}
function bridgeClearCfg() {
  try { localStorage.removeItem(PB_BRIDGE_CFG_KEY); } catch { /* 忽略 */ }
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

// 探测：hash（启动器新开窗口）→ 本浏览器存的上次配置（F5/刷新）。命中就置 ready。
async function bridgeProbe() {
  const candidates = [];
  const h = bridgeParseHash();
  if (h) candidates.push({ ...h, from: "hash" });
  const saved = bridgeLoadCfg();
  if (saved && !(h && h.port === saved.port && h.token === saved.token)) {
    candidates.push({ ...saved, from: "store" });
  }
  if (!candidates.length) { PB_BRIDGE.available = false; return false; }
  PB_BRIDGE.probing = true;
  try {
    for (const cfg of candidates) {
      PB_BRIDGE.base = `http://127.0.0.1:${cfg.port}`;
      PB_BRIDGE.token = cfg.token;
      try {
        const res = await bridgeFetch("/api/ping");
        const j = await res.json();
        if (!j || !j.ok) throw new Error("ping 返回异常");
        PB_BRIDGE.available = true;
        PB_BRIDGE.root = j.root || "";
        bridgeSaveCfg(cfg.port, cfg.token);   // 记下来，F5 之后直接复用
        // 地址栏的令牌**必须保留**：抹掉后按 F5 刷新就找不到服务，会退回浏览器授权。
        // 这是本机应用窗口（无地址栏显示），令牌只在内存/URL 里，不落对外文件不外发。
        if (cfg.from === "store") {
          try { history.replaceState(null, "", `#pb-bridge=${cfg.port}:${cfg.token}`); } catch { /* 忽略 */ }
        }
        bridgeHeartbeatStart();
        return true;
      } catch (err) {
        PB_BRIDGE.lastError = String(err?.message || err);
      }
    }
    // 全部候选失败：**不清配置**——端口与令牌现在是稳定的，下次服务起来还能直接接上
    PB_BRIDGE.available = false;
    return false;
  } finally {
    PB_BRIDGE.probing = false;
  }
}

// 心跳（I53b）：只要窗口开着就一直算「有人用」，服务不会因空闲退出；
// 窗口关掉后没人 ping，服务按 --idle-exit 自己退。连续 3 次失败才认定断开。
function bridgeHeartbeatStart() {
  if (PB_BRIDGE.hbTimer) return;
  PB_BRIDGE.hbFails = 0;
  PB_BRIDGE.hbTimer = setInterval(async () => {
    if (!PB_BRIDGE.available) return;
    try {
      await bridgeFetch("/api/ping");
      PB_BRIDGE.hbFails = 0;
    } catch {
      PB_BRIDGE.hbFails += 1;
      if (PB_BRIDGE.hbFails >= 3) {
        PB_BRIDGE.available = false;
        refreshBridgeBadge();
        toast("本地直连已断开——点顶栏 ⚡ 重连，或重新双击「一键启动」");
      }
    }
  }, 20000);
}

// 断开后手动重连（点顶栏 ⚡）：重新探测一次，成功后立刻恢复写盘能力
async function bridgeReconnect() {
  const ok = await bridgeProbe();
  refreshBridgeBadge();
  if (ok) {
    await bridgeAttach();
    refreshSyncBadge();
    toast("已重新接上本地服务 ✓ 保存可以直接写盘");
    render();
  } else {
    toast("还没连上——请重新双击「一键启动」，再点这里");
  }
  return ok;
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
    // I61：既有写盘链路（writeCalloutsFileNow 等）动笔前会 queryPermission 探测授权。
    // 虚拟句柄背后是本机服务，永远视为已授权——缺这两个方法时报点自动保存在直连下直接抛错。
    async queryPermission() { return "granted"; },
    async requestPermission() { return "granted"; },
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
    async queryPermission() { return "granted"; },    // I61：同文件句柄
    async requestPermission() { return "granted"; },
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
      // I55：把 recursive 透传给服务端——归档（素材池→已录入）要整目录删源文件夹，
      // 早期丢掉这个参数导致服务端只做 rmdir，非空目录必失败、报「文件可能被占用」
      const q = `path=${bridgeEnc(child)}` + (opts.recursive ? "&recursive=1" : "");
      await bridgeFetch(`/api/fs/remove?${q}`, { method: "POST" });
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

// 顶栏状态徽标（I53b）：直连时绿点常显；断开时变琥珀色「⚡ 重连」，点一下立刻重连。
// 有本地配置（之前连过）就一直显示，方便用户知道当前处于哪种保存方式。
function refreshBridgeBadge() {
  const box = document.getElementById("bridge-badge");
  if (!box) return;
  const hasCfg = !!bridgeLoadCfg();
  if (PB_BRIDGE.available) {
    box.hidden = false;
    box.textContent = "⚡ 本地直连";
    box.title = `已直连项目文件夹${PB_BRIDGE.root ? "：" + PB_BRIDGE.root : ""}——保存直接写回磁盘，不用授权（点这里可检测连接）`;
    box.classList.add("on");
    box.classList.remove("off");
  } else if (hasCfg) {
    box.hidden = false;
    box.textContent = "⚡ 重连";
    box.title = "本地服务没响应（可能已被关掉）——点这里重连，或重新双击「一键启动」";
    box.classList.add("off");
    box.classList.remove("on");
  } else {
    box.hidden = true;
  }
}

// 启动时尝试接入；返回是否成功（app.js 的 boot 会用）
async function bridgeBoot() {
  const ok = await bridgeProbe();
  if (ok) await bridgeAttach();
  refreshBridgeBadge();   // 连不上但有旧配置时也显示「⚡ 重连」，让用户知道能点
  return ok;
}

// 徽标点击（I53b）：直连时=自检一次；断开时=重连
function bridgeBadgeInit() {
  const box = document.getElementById("bridge-badge");
  if (!box || box.dataset.bound) return;
  box.dataset.bound = "1";
  box.addEventListener("click", async () => {
    if (PB_BRIDGE.available) {
      try {
        await bridgeFetch("/api/ping");
        toast("本地直连正常 ✓ 保存会直接写回项目文件");
      } catch {
        PB_BRIDGE.available = false;
        refreshBridgeBadge();
        toast("连接已断——再点一下重连");
      }
    } else {
      await bridgeReconnect();
    }
  });
}
