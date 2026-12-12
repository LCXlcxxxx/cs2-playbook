# -*- coding: utf-8 -*-
r"""pb_app.py — 本地桥服务（自用版「打开即用」的核心）。

为什么需要它
-----------
双击 index.html 走的是 file:// 协议，浏览器对「网页改硬盘文件」有硬性安全限制：
每次重启浏览器/电脑，文件夹授权都会过期，必须手动点「允许」。见 pb-sync.js 的
initRootHandle / initFsHandle（rootPerm/fsStatus 两套旗标在兜这件事）。

本服务的作用：浏览器不再直接碰磁盘，改成 POST 给本机 http://127.0.0.1:<端口>，
由 Python 直接读写项目目录。于是：
  · 零授权、零弹窗、开机即用；
  · 浏览器的覆盖层（I19）照旧是暂存+对账层，只是最终落地由本服务完成；
  · 发布包（pb pack 的 zip）完全不含本文件，朋友版仍是纯静态。

安全边界（重要）
----------------
1. 只监听 127.0.0.1，且校验 Origin 必须是 file://（null）或本机页面。
2. 所有路径都经 _safe_join 归一化，禁止逃出项目根目录。
3. 每次启动生成随机 token，写在 <root>/.pb-bridge.json（不入 git），页面从
   同目录读取……不，file:// 读不到，所以 token 由启动器通过 URL hash 传给页面，
   页面所有请求带上 X-PB-Token。无 token 的请求一律 403。
   这挡住「别的网页偷偷往本机服务写文件」（CSRF/端口扫描后滥用）。
4. 只需要标准库（http.server / json / pathlib），零第三方依赖（宪法 §一.4）。

协议（全部 JSON）
-----------------
GET  /api/ping                       -> {ok, root, version, tokenRequired}
GET  /api/fs/list?path=<相对路径>     -> {entries:[{name, kind:"file"|"directory"}]}
GET  /api/fs/read?path=<相对路径>     -> 原始字节（Content-Type: application/octet-stream）
POST /api/fs/write?path=<相对路径>    -> body 原始字节，自动建父目录
POST /api/fs/mkdir?path=<相对路径>    -> {ok}
POST /api/fs/remove?path=<相对路径>   -> {ok, existed}（文件或空目录）
POST /api/fs/rename?from=&to=         -> {ok}
POST /api/shutdown                    -> {ok}（启动器关窗后调用）

用法
----
  python tools\pb_app.py --root "D:\...\CS2"          # 前台（调试用）
  pythonw tools\pb_app.py --root "..." --idle-exit 30 # 无窗口（启动器调用）

任何时候都不改项目文件内容，只负责搬运字节；写盘语义与 File System Access API
一致（write 覆盖、create 自动建父目录）。
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.1"
PORT_FILE = ".pb-bridge-port"
TOKEN_FILE = ".pb-bridge-token"
DEFAULT_PORT = 18123          # 固定端口：F5/重新打开都能找到同一个服务，不必重新授权
MAX_BODY = 64 * 1024 * 1024  # 单次写入上限 64MB（GIF 动图可能上 5MB+）

# 允许的相对路径根（这些目录可读写；其余一律拒绝，防止误删源码）
ALLOWED_PREFIXES = (
    "data/", "media/", "tactics/", "build/", "文件夹批量录入/",
)

_CTYPES = {
    ".json": "application/json",
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",          # I59：图标全是 SVG，漏了这条会让 <img> 全裂
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".map": "application/json",
}


def _log(msg: str) -> None:
    try:
        sys.stderr.write(msg + "\n")
        sys.stderr.flush()
    except Exception:
        pass


class BridgeState:
    def __init__(self, root: Path, token: str, idle_exit: int | None):
        self.root = root.resolve()
        self.token = token
        self.idle_exit = idle_exit
        self.last_hit = time.time()
        self.stopping = threading.Event()

    def touch(self) -> None:
        self.last_hit = time.time()

    def normalize(self, rel: str) -> Path:
        """相对路径 -> 绝对路径；越界或落在禁止区一律 ValueError。"""
        rel = (rel or "").replace("\\", "/").lstrip("/")
        # 拒绝 .. 与盘符、UNC
        if ":" in rel.split("/")[0]:
            raise ValueError("绝对路径不允许")
        parts = [p for p in rel.split("/") if p not in ("", ".")]
        if any(p == ".." for p in parts):
            raise ValueError("路径不允许越界")
        target = self.root.joinpath(*parts) if parts else self.root
        resolved = target.resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise ValueError("路径不在项目目录内")
        relposix = resolved.relative_to(self.root).as_posix() if resolved != self.root else ""
        if relposix:
            ok = any(relposix == p.rstrip("/") or relposix.startswith(p) for p in ALLOWED_PREFIXES)
            if not ok:
                raise ValueError(f"路径不在可写白名单内：{relposix}")
        return resolved


class Handler(BaseHTTPRequestHandler):
    server_version = f"PBApp/{VERSION}"
    protocol_version = "HTTP/1.1"
    state: BridgeState = None  # type: ignore[assignment]

    # ---------------- 基础 ----------------
    def log_message(self, fmt, *args):  # 静默访问日志（无控制台）
        pass

    def _cors(self) -> None:
        origin = self.headers.get("Origin")
        # file:// 页面的 Origin 是字符串 "null"——必须原样回显，否则浏览器按 CORS 拦死
        if origin and (origin == "null" or origin.startswith(
                ("file://", "http://127.0.0.1", "http://localhost"))):
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-PB-Token")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Vary", "Origin")

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True  # 同源导航/直连（curl 调试）
        return origin == "null" or origin.startswith(("file://", "http://127.0.0.1", "http://localhost"))

    def _token_ok(self) -> bool:
        if not self.state.token:
            return True
        got = self.headers.get("X-PB-Token") or ""
        return secrets.compare_digest(got, self.state.token)

    def _json(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError):
            pass

    def _bytes(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError):
            pass

    def _query(self) -> dict:
        parsed = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        out = {k: v[0] for k, v in q.items()}
        out["__path__"] = parsed.path
        return out

    # I58：桌面版静态文件服务（只读）。路径限定在项目根内，禁止目录穿越。
    def _serve_static(self, route: str) -> None:
        rel = urllib.parse.unquote(route).lstrip("/") or "index.html"
        if rel.endswith("/"):
            rel += "index.html"
        parts = [p for p in rel.replace("\\", "/").split("/") if p not in ("", ".")]
        if any(p == ".." for p in parts):
            self._bytes(400, b"bad path", "text/plain; charset=utf-8")
            return
        target = self.state.root.joinpath(*parts).resolve()
        if target != self.state.root and self.state.root not in target.parents:
            self._bytes(403, b"forbidden", "text/plain; charset=utf-8")
            return
        # 不暴露服务和开发文件
        if target.suffix.lower() in (".py", ".pyc", ".spec", ".log") or target.name.startswith(".pb-"):
            self._bytes(404, b"not found", "text/plain; charset=utf-8")
            return
        if not target.is_file():
            self._bytes(404, b"not found", "text/plain; charset=utf-8")
            return
        ctype = _CTYPES.get(target.suffix.lower())
        if ctype is None:
            # I59：未知类型不再用 octet-stream 静默返回——图片/字体被当成二进制下载会
            # 直接裂成图标占位（SVG 就是这么裂的）。走文本探测兜底，仍按可读文本返回。
            ctype = "text/plain; charset=utf-8"
        try:
            data = target.read_bytes()
        except OSError:
            self._bytes(500, b"read error", "text/plain; charset=utf-8")
            return
        # 图片/字体/媒体给短缓存（窗口重开不用重下），页面与脚本不缓存（改完刷新即时生效）
        cache = ("max-age=3600" if ctype.startswith(("image/", "font/", "video/"))
                 else "no-cache")
        self._bytes(200, data, ctype, {"Cache-Control": cache})

    # ---------------- 动词 ----------------
    def do_OPTIONS(self):
        self.state.touch()
        if not self._origin_ok():
            self._json(403, {"ok": False, "error": "origin"})
            return
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self.state.touch()
        q = self._query()
        route = q["__path__"]
        # I58：静态文件（桌面版走 http://127.0.0.1:PORT/index.html，不再是 file://）。
        # 只读、限定在项目目录内、仍要求 Origin 合法；不带 /api/ 前缀的都当静态请求。
        if not route.startswith("/api/"):
            if not self._origin_ok():
                self._bytes(403, b"forbidden", "text/plain; charset=utf-8")
                return
            self._serve_static(route)
            return
        if not self._origin_ok() or not self._token_ok():
            self._json(403, {"ok": False, "error": "forbidden"})
            return
        try:
            if route == "/api/ping":
                self._json(200, {"ok": True, "root": self.state.root.name,
                                 "version": VERSION, "tokenRequired": bool(self.state.token)})
                return
            if route == "/api/fs/list":
                p = self.state.normalize(q.get("path", ""))
                if not p.is_dir():
                    self._json(404, {"ok": False, "error": "not a directory"})
                    return
                entries = []
                with os.scandir(p) as it:
                    for e in it:
                        entries.append({"name": e.name, "kind": "directory" if e.is_dir() else "file"})
                entries.sort(key=lambda x: x["name"].lower())
                self._json(200, {"ok": True, "entries": entries})
                return
            if route == "/api/fs/read":
                p = self.state.normalize(q.get("path", ""))
                if not p.is_file():
                    self._json(404, {"ok": False, "error": "not found"})
                    return
                ctype = _CTYPES.get(p.suffix.lower(), "application/octet-stream")
                self._bytes(200, p.read_bytes(), ctype)
                return
            if route == "/api/fs/stat":
                p = self.state.normalize(q.get("path", ""))
                self._json(200, {"ok": True, "exists": p.exists(),
                                 "kind": ("directory" if p.is_dir() else "file") if p.exists() else None,
                                 "size": p.stat().st_size if p.is_file() else 0})
                return
            if route == "/api/fs/exists":
                p = self.state.normalize(q.get("path", ""))
                self._json(200, {"ok": True, "exists": p.exists()})
                return
            self._json(404, {"ok": False, "error": "unknown route"})
        except ValueError as e:
            self._json(400, {"ok": False, "error": str(e)})
        except OSError as e:
            self._json(500, {"ok": False, "error": str(e)})

    def do_POST(self):
        self.state.touch()
        if not self._origin_ok() or not self._token_ok():
            self._json(403, {"ok": False, "error": "forbidden"})
            return
        q = self._query()
        route = q["__path__"]
        try:
            if route == "/api/shutdown":
                self._json(200, {"ok": True})
                threading.Thread(target=self._stop_soon, daemon=True).start()
                return
            if route == "/api/fs/write":
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY:
                    self._json(413, {"ok": False, "error": "body too large"})
                    return
                data = self.rfile.read(n) if n else b""
                p = self.state.normalize(q.get("path", ""))
                p.parent.mkdir(parents=True, exist_ok=True)
                # 原子写：先写 .tmp 再替换，避免半截文件（写盘中断也不毁旧内容）
                tmp = p.with_name(p.name + ".pb-tmp")
                tmp.write_bytes(data)
                os.replace(tmp, p)
                self._json(200, {"ok": True, "size": len(data)})
                return
            if route == "/api/fs/append":
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY:
                    self._json(413, {"ok": False, "error": "body too large"})
                    return
                data = self.rfile.read(n) if n else b""
                p = self.state.normalize(q.get("path", ""))
                p.parent.mkdir(parents=True, exist_ok=True)
                with open(p, "ab") as f:
                    f.write(data)
                self._json(200, {"ok": True, "size": p.stat().st_size})
                return
            if route == "/api/fs/mkdir":
                p = self.state.normalize(q.get("path", ""))
                p.mkdir(parents=True, exist_ok=True)
                self._json(200, {"ok": True})
                return
            if route == "/api/fs/remove":
                p = self.state.normalize(q.get("path", ""))
                existed = p.exists()
                # recursive 参数：File System Access API 的 removeEntry(name, {recursive:true})
                # 语义是连内容一起删。归档流程（素材池 -> 已录入）正是先复制再整目录删源，
                # 早期只做 rmdir（仅空目录）导致源目录里有原图时必然失败、报「文件可能被占用」。
                recursive = (q.get("recursive") or "").lower() in ("1", "true", "yes")
                if p.is_dir():
                    if recursive:
                        import shutil as _shutil
                        _shutil.rmtree(p, ignore_errors=False)
                    else:
                        try:
                            p.rmdir()   # 默认只删空目录，避免误删内容
                        except OSError:
                            self._json(409, {"ok": False, "error": "directory not empty"})
                            return
                elif p.exists():
                    p.unlink()
                self._json(200, {"ok": True, "existed": existed})
                return
            if route == "/api/fs/rename":
                src = self.state.normalize(q.get("from", ""))
                dst = self.state.normalize(q.get("to", ""))
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.replace(src, dst)
                self._json(200, {"ok": True})
                return
            self._json(404, {"ok": False, "error": "unknown route"})
        except ValueError as e:
            self._json(400, {"ok": False, "error": str(e)})
        except OSError as e:
            self._json(500, {"ok": False, "error": str(e)})

    def _stop_soon(self):
        time.sleep(0.05)
        self.state.stopping.set()


def _idle_watchdog(state: BridgeState):
    """无窗口模式下：长时间没人用就自动退出（关窗即退）。"""
    while not state.stopping.wait(1.0):
        if state.idle_exit and (time.time() - state.last_hit) > state.idle_exit:
            _log(f"[pb-app] idle {state.idle_exit}s, exit")
            state.stopping.set()
            break


class _SingleInstanceServer(ThreadingHTTPServer):
    """禁止 SO_REUSEADDR：Windows 上它允许两个进程绑同一端口，
    用户重复双击「一键启动」就会出现两个服务抢写同一批文件。关掉后第二个实例
    会直接 BindError 退出（下面的逻辑当作「已在运行」静默处理）。"""
    allow_reuse_address = False


def _instance_alive(port: int, token: str) -> bool:
    """判断该端口上跑的是不是**同一个令牌的**我们的服务（I57 修）。

    此前只要收到 200/403 就认为「已在运行」并静默退出——但 403 只说明「有个服务在，
    但令牌不对」。旧实例用着别的令牌、端口被别的程序占着，都会走到这条分支，结果
    新实例退出、页面拿着文件里的令牌永远 403，只能一直看到「重连」。
    现在要求**用本次要用的令牌 ping 通**（200）才算同源实例。
    """
    import http.client
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2.0)
        conn.request("GET", "/api/ping",
                     headers={"Origin": "null", "X-PB-Token": token})
        resp = conn.getresponse()
        body = resp.read(400)
        conn.close()
        if resp.status != 200:
            return False
        return b'"ok": true' in body or b'"ok":true' in body
    except OSError:
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CS2 Playbook 本地桥服务")
    ap.add_argument("--root", required=True, help="项目根目录（含 index.html）")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"监听端口（默认 {DEFAULT_PORT}；0=随机）")
    ap.add_argument("--idle-exit", type=int, default=0, help="空闲多少秒自动退出（0=不退出）")
    ap.add_argument("--token", default="", help="访问令牌（留空=沿用 .pb-bridge-token，没有则新建）")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not (root / "index.html").exists():
        _log(f"[pb-app] 不是项目根目录（缺 index.html）：{root}")
        return 2

    # 令牌稳定化（I53b）：优先用 --token，其次沿用上次的 .pb-bridge-token。
    # 令牌每次启动都换的话，页面 F5 刷新后手里的旧令牌就失效了，只能退回浏览器授权；
    # 固定令牌 + 固定端口 = 刷新、重开窗口都能直接接上同一个服务。
    token = args.token
    tok_path = root / TOKEN_FILE
    if not token:
        try:
            token = tok_path.read_text(encoding="utf-8").strip()
        except OSError:
            token = ""
    if not token:
        token = secrets.token_urlsafe(18)

    state = BridgeState(root, token, args.idle_exit or None)
    Handler.state = state

    # 单实例（I53b/I57）：只有**同令牌**的服务在跑才算「已有实例」直接复用。
    # 若端口被别的进程或旧令牌实例占着（_instance_alive 返回 False），不能静默退出——
    # 否则页面拿着文件里的令牌永远 403。此时换一个空闲端口起来，并把新端口写盘，
    # 启动器据此打开窗口即可正常直连。
    if args.port and _instance_alive(args.port, token):
        _log(f"[pb-app] port {args.port} already serving with same token; reuse")
        try:
            (root / PORT_FILE).write_text(str(args.port), encoding="utf-8")
            tok_path.write_text(token, encoding="utf-8")
        except OSError:
            pass
        return 0

    bind_port = args.port
    try:
        srv = _SingleInstanceServer(("127.0.0.1", bind_port), Handler)
    except OSError as e:
        if bind_port == 0:
            _log(f"[pb-app] cannot bind 127.0.0.1:0 ({e})")
            return 1
        # 固定端口被占（旧令牌实例/别的程序）→ 退到随机空闲端口，保证服务能起来
        _log(f"[pb-app] port {bind_port} busy ({e}); falling back to an ephemeral port")
        try:
            srv = _SingleInstanceServer(("127.0.0.1", 0), Handler)
        except OSError as e2:
            _log(f"[pb-app] cannot bind any port ({e2})")
            return 1
    srv.daemon_threads = True
    port = srv.server_address[1]

    # 端口/令牌落盘，供启动器与页面读取（.gitignore 已排除 .pb-bridge-*）
    try:
        (root / PORT_FILE).write_text(str(port), encoding="utf-8")
        tok_path.write_text(token, encoding="utf-8")
    except OSError as e:
        _log(f"[pb-app] 写端口文件失败：{e}")

    _log(f"[pb-app] listening 127.0.0.1:{port} root={root}")

    if state.idle_exit:
        threading.Thread(target=_idle_watchdog, args=(state,), daemon=True).start()

    try:
        srv.serve_forever(poll_interval=0.2)
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
        # 端口文件删掉（下个实例会重写）；令牌文件**保留**——它是稳定令牌的载体，
        # 删了下次启动就会换新令牌，页面又得重新认一次。
        try:
            (root / PORT_FILE).unlink()
        except OSError:
            pass
        _log("[pb-app] stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
