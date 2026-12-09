# -*- coding: utf-8 -*-
"""pb_tray.py — CS2 道具速查 桌面版（托盘常驻，I58）

用户体验（对齐 QQ 类桌面软件）：
  · 双击 exe → 任务栏托盘出现「GO」小图标 → 自动弹出独立应用窗口（无地址栏）
  · 关掉窗口 ≠ 退出：服务与托盘继续在，随时双击图标重新打开
  · 托盘图标右键 → 打开 / 重新加载 / 打开数据文件夹 / 退出（退出才真正关服务）
  · 数据直接读写 exe 所在目录（就地用项目文件夹），保存零授权零确认
  · 重复双击 exe 不会再起第二个进程，只把已有窗口叫出来

实现要点：
  · 直接复用 tools/pb_app.py 的 BridgeState/Handler（同一套 token/白名单/递归删除逻辑），
    只是把 serve_forever 放到后台线程，主线程跑 pystray。
  · 页面走 http://127.0.0.1:<port>/ 而不是 file://——同源请求不需要 CORS，
    应用窗口地址也更干净；token 仍写进 URL hash，前端逻辑无需改动。
  · 端口固定 18123；被占时用单实例探测（同令牌才算自己人）决定「唤起已有窗口」还是「换端口」。
"""
from __future__ import annotations

import ctypes
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path

# ---- 定位根目录 ----
# 打包成单文件 exe 后，exe 可能被放在项目根，也可能在 dist/ 里。
# 规则：① 未打包时脚本在 tools/，根=上一级；② 打包后从 exe 所在目录起，
# 先看本目录有没有 index.html，没有再向上找（最多 3 层，覆盖 dist/ 这种布局）。
def _resolve_root() -> Path:
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent.parent
    start = Path(sys.executable).resolve().parent
    for cand in (start, start.parent, start.parent.parent, start.parent.parent.parent):
        if (cand / "index.html").exists():
            return cand
    return start   # 都没找到就按 exe 目录（后面会提示缺 index.html）


ROOT = _resolve_root()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools"))

import pb_app  # noqa: E402  复用桥接服务（token/白名单/递归删除全都在这里）

PORT = pb_app.DEFAULT_PORT
TOKEN_FILE = pb_app.TOKEN_FILE
PORT_FILE = pb_app.PORT_FILE
APP_TITLE = "CS2 道具速查"

# ---- 诊断日志：打包成 --noconsole 后看不到报错，写文件便于排查 ----
_LOG_PATH = ROOT / "build" / "_tray.log"
_LOG_LOCK = threading.Lock()


def log(msg) -> None:
    try:
        with _LOG_LOCK:
            _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except Exception:
        pass


# ---------------------------------------------------------------- 小工具
def alert(title: str, msg: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, msg, title, 0x30)
    except Exception:
        print(f"[{title}] {msg}")


def read_token() -> str:
    try:
        return (ROOT / TOKEN_FILE).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def ping(port: int, token: str) -> bool:
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/ping",
            headers={"X-PB-Token": token, "Origin": f"http://127.0.0.1:{port}"},
        )
        with urllib.request.urlopen(req, timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def find_running() -> tuple[int, str] | None:
    """找已经在本机跑着的实例（同目录 + 令牌对得上）。"""
    token = read_token()
    if not token:
        return None
    candidates = []
    try:
        p = int((ROOT / PORT_FILE).read_text(encoding="utf-8").strip())
        candidates.append(p)
    except (OSError, ValueError):
        pass
    if PORT not in candidates:
        candidates.append(PORT)
    for p in candidates:
        if ping(p, token):
            return p, token
    # 默认端口上也许是我们但不带令牌（老版本）——不认，避免误连
    return None


# ---------------------------------------------------------------- 浏览器窗口
def _find_browser() -> str | None:
    cands = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def app_window_alive() -> bool:
    """应用窗口是否还开着（同名窗口存在）。"""
    try:
        import ctypes.wintypes as wt
        found = []
        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

        def cb(hwnd, _):
            n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                ctypes.windll.user32.GetWindowTextW(hwnd, buf, n + 1)
                if APP_TITLE in buf.value and ctypes.windll.user32.IsWindowVisible(hwnd):
                    found.append(hwnd)
            return True

        ctypes.windll.user32.EnumWindows(EnumProc(cb), 0)
        return bool(found)
    except Exception:
        return False


def open_page(port: int, token: str) -> None:
    """用应用窗口打开；没有 Chromium 系浏览器时退回默认浏览器。"""
    url = f"http://127.0.0.1:{port}/index.html#pb-bridge={port}:{token}"
    browser = _find_browser()
    profile = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "CS2Playbook" / "appwin"
    if browser:
        try:
            subprocess.Popen(
                [browser, f"--app={url}", f"--user-data-dir={profile}",
                 "--no-first-run", "--no-default-browser-check",
                 "--disable-features=msEdgeSidebarV2",
                 f"--app-window-size=1400,1600"],
                close_fds=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return
        except Exception:
            pass
    webbrowser.open(url)


# ---------------------------------------------------------------- 托盘图标
def make_icon_image():
    """画一个「GO」小图标（46x46，任务栏尺寸）。"""
    from PIL import Image, ImageDraw, ImageFont

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 圆角深色底 + 青色描边（与查看器配色一致）
    d.rounded_rectangle([2, 2, size - 3, size - 3], radius=16,
                        fill=(16, 20, 28, 255), outline=(90, 162, 247, 255), width=3)
    font = None
    for f in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf",
              r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf"):
        try:
            font = ImageFont.truetype(f, 26)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()
    d.text((size / 2, size / 2 - 1), "GO", font=font, fill=(110, 231, 168, 255),
           anchor="mm")
    return img


# ---------------------------------------------------------------- 服务
class Service:
    def __init__(self, port: int, token: str):
        self.port = port
        self.token = token
        self.state = pb_app.BridgeState(ROOT, token, None)
        pb_app.Handler.state = self.state
        self.srv = pb_app._SingleInstanceServer(("127.0.0.1", port), pb_app.Handler)
        self.srv.daemon_threads = True
        self.thread = threading.Thread(target=self.srv.serve_forever,
                                       kwargs={"poll_interval": 0.3}, daemon=True)

    def start(self):
        self.thread.start()
        try:
            (ROOT / PORT_FILE).write_text(str(self.port), encoding="utf-8")
            (ROOT / TOKEN_FILE).write_text(self.token, encoding="utf-8")
        except OSError:
            pass

    def stop(self):
        try:
            self.srv.shutdown()
        except Exception:
            pass
        try:
            (ROOT / PORT_FILE).unlink()
        except OSError:
            pass


def bring_to_front() -> None:
    """把已有应用窗口提到前台（Windows 限制下尽力而为）。"""
    try:
        import ctypes.wintypes as wt
        targets = []
        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

        def cb(hwnd, _):
            n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                ctypes.windll.user32.GetWindowTextW(hwnd, buf, n + 1)
                if APP_TITLE in buf.value and ctypes.windll.user32.IsWindowVisible(hwnd):
                    targets.append(hwnd)
            return True

        ctypes.windll.user32.EnumWindows(EnumProc(cb), 0)
        for h in targets:
            ctypes.windll.user32.ShowWindow(h, 9)          # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(h)
    except Exception:
        pass


# ---------------------------------------------------------------- main
def main() -> int:
    log(f"=== start frozen={getattr(sys, 'frozen', False)} ROOT={ROOT} ===")
    if not (ROOT / "index.html").exists():
        log("no index.html")
        alert(f"{APP_TITLE} — 启动失败",
              f"没找到 index.html。\n\n请把本程序放在项目文件夹里"
              f"（与 index.html 同一目录）。\n\n当前目录：{ROOT}")
        return 2

    # 单实例：已有服务 → 只唤起窗口，不再起第二个进程
    running = find_running()
    log(f"find_running -> {running}")
    if running:
        port, token = running
        if app_window_alive():
            bring_to_front()
        else:
            open_page(port, token)
        return 0

    token = read_token() or secrets.token_urlsafe(18)
    svc = None
    for attempt in (PORT, 0):   # 先试固定端口，被占就退到随机端口
        try:
            svc = Service(attempt, token)
            log(f"service bound on {svc.port}")
            break
        except OSError as e:
            log(f"bind {attempt} failed: {e}")
            continue
    if svc is None:
        log("no port available")
        alert(f"{APP_TITLE} — 启动失败",
              "本地服务端口被占用，无法启动。\n请关掉其他占用程序后重试。")
        return 1
    svc.start()
    port = svc.port

    try:
        open_page(port, token)
        log(f"opened page on {port}")
    except Exception as e:
        log(f"open_page failed: {e}")

    # ---- 托盘 ----
    try:
        import pystray
        log("pystray imported")
    except ImportError as e:
        log(f"pystray missing: {e}")
        # 没有 pystray（极少见）→ 退化为无托盘常驻，服务照旧可用
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            svc.stop()
        return 0

    def on_open(*_):
        if app_window_alive():
            bring_to_front()
        else:
            open_page(port, token)

    def on_reload(*_):
        open_page(port, token)

    def on_folder(*_):
        try:
            os.startfile(str(ROOT))
        except Exception:
            pass

    def on_exit(*_):
        log("exit from tray")
        # 先让服务优雅停下（会删端口文件），再退出进程；
        # 直接 os._exit 会跳过清理，留下过期的端口文件
        try:
            svc.stop()
        except Exception:
            pass
        try:
            icon.stop()
        except Exception:
            pass
        os._exit(0)

    icon = pystray.Icon(
        "cs2_playbook", make_icon_image(), f"{APP_TITLE} · 服务中",
        pystray.Menu(
            pystray.MenuItem("打开窗口", on_open, default=True),
            pystray.MenuItem("重新加载页面", on_reload),
            pystray.MenuItem("打开数据文件夹", on_folder),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", on_exit),
        ),
    )

    def tip_loop():
        """窗口关掉后把提示改成「点开」；开着时显示「服务中」。"""
        while True:
            time.sleep(4)
            try:
                icon.title = (f"{APP_TITLE} · 窗口已关闭（双击打开）"
                              if not app_window_alive()
                              else f"{APP_TITLE} · 服务中")[:120]
            except Exception:
                pass

    threading.Thread(target=tip_loop, daemon=True).start()
    log("icon.run()")
    icon.run()
    log("icon.run() returned")
    svc.stop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException:
        import traceback
        log("FATAL:\n" + traceback.format_exc())
        raise
