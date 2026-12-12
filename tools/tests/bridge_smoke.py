# -*- coding: utf-8 -*-
r"""bridge_smoke.py — I53 本地直连端到端冒烟（真服务 + 真浏览器）。

与其他用例的区别：run_tests.py 跑的是 http:// 载体下的桩，本文件起**真的**
tools/pb_app.py，用真实 file:// 页面 + --app 窗口验证「零授权直连」整条链路。

由 tools/tests/run_tests.py 的 main() 在用例跑完后调用（可选：缺 playwright 跳过）。
也可单独跑：python -X utf8 tools\tests\bridge_smoke.py
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
APP = ROOT / "tools" / "pb_app.py"


def _python_exe() -> str:
    # 用当前解释器（pb test 已确保它存在）；不需要 pythonw
    return sys.executable


def _free_port() -> int:
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _bridge_params(timeout: float = 25.0):
    """起一个**独立的**测试服务并返回 (port, token, proc)。

    I54 修正：不能复用默认端口 18123——用户平时用「一键启动.bat」开着服务时，
    这里起的新进程会因端口被占而直接退出，随后读到残留的 （旧）端口/令牌文件，
    请求全 403，用例被静默跳过（等于没测）。改为随机端口 + 显式 --token。
    """
    import secrets
    port = _free_port()
    token = secrets.token_urlsafe(18)
    proc = subprocess.Popen(
        [_python_exe(), "-X", "utf8", str(APP), "--root", str(ROOT),
         "--port", str(port), "--token", token, "--idle-exit", "0"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(ROOT),
    )
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if _api(port, token, "/api/ping"):
                return port, token, proc
        except Exception:
            pass
        if proc.poll() is not None:
            break
        time.sleep(0.15)
    proc.kill()
    return None, None, None


def _api(port: int, token: str, path: str, data: bytes | None = None, expect_error=False):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data, headers={"X-PB-Token": token}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if expect_error:
            return e.code
        raise


def run() -> tuple[bool, list[str]]:
    notes: list[str] = []
    port, token, proc = _bridge_params()
    if not port:
        return False, ["测试服务未能启动（可能是 Python 不可用，或端口被占用）"]
    probe_dir = ROOT / "build" / "_bridge_smoke"
    probe_file = probe_dir / "probe.txt"
    try:
        # ---- 1. 服务端 API ----
        ping = json.loads(_api(port, token, "/api/ping"))
        if not ping.get("ok"):
            return False, ["ping 失败"]
        ents = json.loads(_api(port, token, "/api/fs/list?path=data/entries"))["entries"]
        if len(ents) < 50:
            return False, [f"条目列表过少：{len(ents)}"]

        md = _api(port, token, f"/api/fs/read?path={ents[0]['name'] and 'data/entries/' + ents[0]['name']}")
        if not md:
            return False, ["读取条目为空"]

        _api(port, token, "/api/fs/write?path=build/_bridge_smoke/probe.txt", b"hello-bridge")
        back = _api(port, token, "/api/fs/read?path=build/_bridge_smoke/probe.txt")
        if back != b"hello-bridge":
            return False, [f"写读往返不一致：{back!r}"]
        if not probe_file.exists():
            return False, ["写盘未落到真实磁盘"]
        _api(port, token, "/api/fs/remove?path=build/_bridge_smoke/probe.txt", b"")
        if probe_file.exists():
            return False, ["删除未生效"]

        # 越界 / 白名单外必须拒绝
        code = _api(port, token, "/api/fs/read?path=../../windows/win.ini", expect_error=True)
        if code != 400:
            return False, [f"越界路径应 400，实际 {code}"]
        code = _api(port, token, "/api/fs/write?path=tools/hacked.py", b"x", expect_error=True)
        if code != 400:
            return False, [f"白名单外写应 400，实际 {code}"]

        # I55：目录删除必须支持 recursive——归档流程（素材池 -> 已录入）是「先复制再整目录删源」，
        # 早期服务端只做 rmdir，源目录里有原图时必然失败，界面报「文件可能被占用」
        probe_dir = ROOT / "文件夹批量录入" / "_i55_archive_probe"
        probe_dir.mkdir(parents=True, exist_ok=True)
        for i in range(3):
            (probe_dir / f"img{i}.jpg").write_bytes(b"x" * 128)
        rel = urllib.parse.quote("文件夹批量录入/_i55_archive_probe", safe="/")
        code = _api(port, token, f"/api/fs/remove?path={rel}", b"", expect_error=True)
        if code != 409:
            return False, [f"非空目录未带 recursive 应 409（保护语义），实际 {code}"]
        if not probe_dir.exists():
            return False, ["409 时目录不应被删"]
        code = _api(port, token, f"/api/fs/remove?path={rel}&recursive=1", b"", expect_error=True)
        if code != 200 and probe_dir.exists():
            return False, [f"recursive 删除非空目录应成功，实际 {code!r}"]
        if probe_dir.exists():
            return False, ["recursive 删除后目录应消失"]

        # I57：端口上的服务若是「不同令牌」的旧实例，新进程不能静默复用——
        # 否则页面永远 403、一直显示「重连」。这里直接验证 _instance_alive 的判定语义。
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("pb_app_mod", str(APP))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            # 用错误令牌探测：服务活着但令牌不匹配 → 必须返回 False（不能当作可复用实例）
            if mod._instance_alive(port, "totally-wrong-token"):
                return False, ["不同令牌的实例不应被判定为可复用（否则新实例静默退出、页面永远 403）"]
            # 用正确令牌探测：应 True
            if not mod._instance_alive(port, token):
                return False, ["同令牌实例应被判定为可复用"]
        except Exception as e:  # noqa: BLE001
            return False, [f"单实例探活校验失败：{e}"]

        # I58：桌面版走 http://127.0.0.1 打开页面（不再是 file://），需要静态文件服务。
        # 断言：能取到 index.html、能取到 assets/js 脚本、禁止目录穿越、不暴露 .py
        import urllib.request as _ur
        def _get(path):
            try:
                req = _ur.Request(f"http://127.0.0.1:{port}{path}")
                with _ur.urlopen(req, timeout=10) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, b""

        code, body = _get("/index.html")
        if code != 200 or b"<!DOCTYPE html" not in body[:200]:
            return False, [f"桌面版需要静态文件服务，取 /index.html 失败：{code}"]
        code, body = _get("/assets/js/pb-bridge.js")
        if code != 200 or b"PB_BRIDGE" not in body:
            return False, [f"静态脚本读取失败：{code}"]
        # I59：SVG 图标必须以 image/svg+xml 返回，否则 <img> 全部裂成占位
        try:
            req = _ur.Request(f"http://127.0.0.1:{port}/assets/icons/icon-smoke.svg")
            with _ur.urlopen(req, timeout=10) as r:
                ctype = r.headers.get("Content-Type") or ""
                if "svg" not in ctype:
                    return False, [f"SVG 图标 Content-Type 应为 image/svg+xml，实际 {ctype!r}"]
        except urllib.error.HTTPError as e:
            return False, [f"SVG 图标读取失败：{e.code}"]
        code, _ = _get("/../tools/pb_app.py")
        if code == 200:
            return False, ["目录穿越不应被允许"]
        code, _ = _get("/tools/pb_app.py")
        if code == 200:
            return False, [".py 源文件不应通过静态服务暴露"]

        # 无 token 必须 403
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/ping")
        try:
            urllib.request.urlopen(req, timeout=10)
            return False, ["无 token 请求竟被放行"]
        except urllib.error.HTTPError as e:
            if e.code != 403:
                return False, [f"无 token 应 403，实际 {e.code}"]

        # ---- 2. 浏览器端接管 ----
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            notes.append("playwright 缺失，跳过浏览器端验证")
            return True, notes

        url = f"file:///{str(ROOT).replace(os.sep, '/')}/index.html#pb-bridge={port}:{token}"
        with tempfile.TemporaryDirectory(prefix="pb_smoke_") as tmp:
            with sync_playwright() as pw:
                # 有 Edge 就用真 Chromium（与用户实际打开方式一致），否则用自带内核
                kw = {"args": ["--no-first-run"]}
                edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
                if edge.exists():
                    kw["executable_path"] = str(edge)
                ctx = pw.chromium.launch_persistent_context(tmp, headless=True, **kw)
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(url)
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(2500)
                st = page.evaluate("""() => ({
                    available: PB_BRIDGE.available,
                    rootPerm: rootPerm,
                    fsStatus: fsStatus,
                    hasHandle: !!rootDirHandle,
                    badge: (() => { const b = document.getElementById('bridge-badge');
                                    return b && !b.hidden ? b.textContent : null; })(),
                    hash: location.hash,
                    entries: (window.PLAYBOOK?.entries || []).length,
                })""")
                if not st["available"] or st["rootPerm"] != "ready" or st["fsStatus"] != "ready":
                    ctx.close()
                    return False, [f"页面未接管：{st}"]
                if not st["hasHandle"]:
                    ctx.close()
                    return False, ["虚拟根句柄未挂上"]
                if not st["badge"] or "本地直连" not in st["badge"]:
                    ctx.close()
                    return False, [f"顶栏徽标未显示：{st['badge']!r}"]
                # I53b：hash 里的令牌必须保留——抹掉它 F5 刷新就断链、退回浏览器授权（用户实测反馈）
                if not st["hash"]:
                    ctx.close()
                    return False, ["地址栏令牌被抹掉了（会导致 F5 后要重新授权）"]
                if st["entries"] < 50:
                    ctx.close()
                    return False, [f"条目未渲染：{st['entries']}"]

                # 真实读写：目录遍历 + 写盘往返 + 删
                io = page.evaluate("""async () => {
                    const dir = await entriesDir(false);
                    const names = [];
                    for await (const [n, h] of dir.entries()) if (h.kind === 'file') names.push(n);
                    const fh = await dir.getFileHandle(names[0]);
                    const head = (await (await fh.getFile()).text()).slice(0, 20);
                    const wh = await dir.getFileHandle('_bridge_probe.md', { create: true });
                    const w = await wh.createWritable();
                    await w.write('# probe\\n'); await w.close();
                    const back = await (await (await dir.getFileHandle('_bridge_probe.md')).getFile()).text();
                    await (await dir.getFileHandle('_bridge_probe.md')).remove();
                    return { n: names.length, head, back };
                }""")
                if io["n"] < 50:
                    ctx.close()
                    return False, [f"浏览器列目录异常：{io['n']}"]
                if io["back"] != "# probe\n":
                    ctx.close()
                    return False, [f"浏览器写盘往返失败：{io['back']!r}"]
                if (ROOT / "data" / "entries" / "_bridge_probe.md").exists():
                    ctx.close()
                    return False, ["探针文件未清理"]

                # ---- I53b：F5 刷新必须仍然直连（用户实测反馈：刷新后又要求授权）----
                page.reload(wait_until="domcontentloaded")
                page.wait_for_timeout(2200)
                after = page.evaluate("""() => ({
                    available: PB_BRIDGE.available, rootPerm: rootPerm,
                    fsStatus: fsStatus, hash: location.hash,
                })""")
                if not after["available"] or after["rootPerm"] != "ready" or after["fsStatus"] != "ready":
                    ctx.close()
                    return False, [f"F5 刷新后直连丢失（会退回浏览器授权）：{after}"]
                if not after["hash"]:
                    ctx.close()
                    return False, ["F5 后 hash 丢失"]

                # ---- I53b：无 hash 打开时靠 localStorage 配置恢复 ----
                page.goto(f"file:///{str(ROOT).replace(os.sep, '/')}/index.html")
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(2200)
                restored = page.evaluate("""() => ({
                    available: PB_BRIDGE.available, hash: location.hash,
                    badge: (() => { const b = document.getElementById('bridge-badge');
                                    return b && !b.hidden ? b.textContent : null; })(),
                })""")
                if not restored["available"]:
                    ctx.close()
                    return False, [f"无 hash 时应靠本浏览器配置恢复直连：{restored}"]
                if not restored["hash"]:
                    ctx.close()
                    return False, ["恢复后应把 hash 补回来"]

                # ---- I53b：服务停掉后刷新 → 显示可点「重连」，不是静默失败 ----
                proc.terminate()
                try:
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    proc.kill()
                page.reload(wait_until="domcontentloaded")
                page.wait_for_timeout(2200)
                down = page.evaluate("""() => ({
                    available: PB_BRIDGE.available,
                    badge: (() => { const b = document.getElementById('bridge-badge');
                                    return b && !b.hidden ? b.textContent : null; })(),
                })""")
                if down["available"]:
                    ctx.close()
                    return False, ["服务已停却仍报直连"]
                if not down["badge"] or "重连" not in down["badge"]:
                    ctx.close()
                    return False, [f"断开后顶栏应显示「重连」：{down['badge']!r}"]

                if errs:
                    ctx.close()
                    return False, [f"页面报错：{errs[:3]}"]

                ctx.close()

        notes.append(f"条目 {len(ents)} / 浏览器读写往返 + F5 续连 + 断线可重连 OK")
        return True, notes
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
        # 只清测试自己可能留下的临时产物；**不动** .pb-bridge-token（那是用户正常使用的
        # 稳定令牌，删了下次一键启动就换新的，页面得重新认一次）
        for f in (".pb-bridge-port",):
            try:
                (ROOT / f).unlink()
            except OSError:
                pass
        shutil.rmtree(probe_dir, ignore_errors=True)


def main() -> int:
    ok, notes = run()
    for n in notes:
        print(("  NOTE  " if ok else "  FAIL  ") + n)
    print("bridge_smoke:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
