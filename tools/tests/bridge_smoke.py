# -*- coding: utf-8 -*-
r"""bridge_smoke.py — I53 本地直连端到端冒烟（真服务 + 真浏览器）。

与其他用例的区别：run_tests.py 跑的是 http:// 载体下的桩，本文件起**真的**
tools/pb_app.py，用真实页面验证「零授权直连」整条链路。

由 tools/tests/run_tests.py 的 main() 在用例跑完后调用（可选：缺 playwright 跳过）。
也可单独跑：python -X utf8 tools\tests\bridge_smoke.py

I61 起跑在**隔离沙箱根目录**里（_make_scratch：复制 index/assets/data/build/data.js 到临时目录）：
- 早期直接拿项目根当 --root：测试服务一启动就把用户的 .pb-bridge-port 覆盖成随机端口，
  收尾又把它删掉——用户下次双击 exe 会找不到正在跑的实例，起第二个服务、换端口换源。
- 本轮新增的用例会真写条目/图片/报点/素材归档，更不能落在用户正在用的项目里。
用户的项目文件与端口/令牌文件在这里**一个字节都不碰**。
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
APP = ROOT / "tools" / "pb_app.py"


def _python_exe() -> str:
    # 用当前解释器（pb test 已确保它存在）；不需要 pythonw
    return sys.executable


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _make_scratch() -> tuple[Path, dict]:
    """隔离沙箱：够页面跑起来的最小拷贝 + 一组素材池测试图。返回 (根目录, 测试素材信息)。"""
    tmp = Path(tempfile.mkdtemp(prefix="pb_bridge_root_"))
    for rel in ("index.html", "help.html"):
        if (ROOT / rel).exists():
            shutil.copy2(ROOT / rel, tmp / rel)
    for d in ("assets", "data", "tactics"):
        if (ROOT / d).exists():
            shutil.copytree(ROOT / d, tmp / d, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp / "build").mkdir()
    shutil.copy2(ROOT / "build" / "data.js", tmp / "build" / "data.js")

    # 素材池：3 张真实 jpg 放进「荒漠迷城」子文件夹，文件名按 I52 命名规范
    callouts = json.loads((ROOT / "data" / "callouts.json").read_text(encoding="utf-8")).get("de_mirage") or []
    names = [c.get("name", "") for c in callouts if c.get("name")]
    bad = '\\/:*?"<>|'
    origin, target = names[0], names[1]
    for ch in bad:
        origin = origin.replace(ch, "")
        target = target.replace(ch, "")
    group = "荒漠迷城"
    gdir = tmp / "文件夹批量录入" / group
    gdir.mkdir(parents=True)
    if (ROOT / "文件夹批量录入" / "README.md").exists():
        shutil.copy2(ROOT / "文件夹批量录入" / "README.md", tmp / "文件夹批量录入" / "README.md")
    jpgs = sorted((ROOT / "media" / "de_mirage").glob("*/*.jpg"), key=lambda p: p.stat().st_size)
    if len(jpgs) < 3 or not origin or not target or origin == target:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("沙箱素材不足：需要 media/de_mirage 下至少 3 张 jpg 与两个不同的 Mirage 报点名")
    stems = []
    for i in range(3):
        stem = f"T {origin}丢{target}烟，原地左键直投 ({i + 1})"
        shutil.copy2(jpgs[i], gdir / f"{stem}.jpg")
        stems.append(stem)
    return tmp, {"group": group, "origin": origin, "target": target, "stem": stems[0]}


def _bridge_params(scratch: Path, timeout: float = 25.0):
    """起一个**独立的**测试服务并返回 (port, token, proc)。

    I54 修正：不能复用默认端口 18123——用户平时用桌面版开着服务时，这里起的新进程会因
    端口被占而直接退出，随后读到残留的（旧）端口/令牌文件，请求全 403，用例被静默跳过。
    随机端口 + 显式 --token + 沙箱根目录：与用户正在跑的实例零交集。
    """
    port = _free_port()
    token = secrets.token_urlsafe(18)
    proc = subprocess.Popen(
        [_python_exe(), "-X", "utf8", str(APP), "--root", str(scratch),
         "--port", str(port), "--token", token, "--idle-exit", "0"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(scratch),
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


def _get(port: int, path: str):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, b"", None


def _rebuild_in_scratch(scratch: Path) -> tuple[int, str]:
    """I63：在沙箱里真跑一次 `pb build`（= 用户双击「同步并打包.bat」的第一步）。

    pb.py 按「自身所在目录的上一级」定项目根，所以把它（连同拼音表）复制进沙箱的 tools/ 再跑；
    沙箱里没有的素材只产生 WARN（缺图槽），不会拦 build。返回 (退出码, 输出)。"""
    (scratch / "tools").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "tools" / "pb.py", scratch / "tools" / "pb.py")
    if (ROOT / "tools" / "pydict.json").is_file():
        shutil.copy2(ROOT / "tools" / "pydict.json", scratch / "tools" / "pydict.json")
    r = subprocess.run([_python_exe(), "-X", "utf8", "pb.py", "build"], cwd=str(scratch / "tools"),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


# ---- 页面脚本（非 f-string：JS 花括号原样保留）----
# I61：分拣台导入前会调 initRootHandle()。原生逻辑会把虚拟句柄顶掉——导入只进浏览器暂存。
JS_SORT_IMPORT = """async (arg) => {
  const { origin, target } = arg;
  sortSt.globalMap = "";
  openSortStation();                 // 走真实入口（建 DOM），不绕过任何环节
  try {
    sortSt.rows.length = 0;          // 入口自带的空行不要
    await sortScanPool();
    const groups = [...new Set([...sortSt.pool.values()].map(i => i.group))];
    if (groups.length !== 1) return { error: "素材池分组异常: " + JSON.stringify(groups) };
    await sortAutoGroup(groups[0]);  // ⏩ 成组：每 3 张一行
    const row = sortSt.rows[0];
    row.origin = origin; row.targets = [target];   // 人只核对：起点/目标
    const before = { rootPerm, hasHandle: !!rootDirHandle };
    await sortImportAll();
    const ov = entryOverrides();
    const e = data.entries.find(x => x.id === row.id);
    return {
      before,
      after: { rootPerm, hasHandle: !!rootDirHandle, fsStatus },
      id: row.id, map: e?.map, origin: e?.origin, target: e?.target,
      images: (e?.images || []).map(i => i.path),
      written: ov.written?.[row.id],
      pending: await pendingWorkCount(),
      idbLeft: (await allIdbImages()).length,
    };
  } finally { closeSortStation(); }
}"""

JS_CALL_OUTS = """async () => {
  const before = { fsStatus, hasFs: !!fsHandle };
  await initFsHandle();              // 报点编辑器打开时会调它——不许把直连句柄换成 null
  const after = { fsStatus, hasFs: !!fsHandle };
  const arr = editableCalloutsFor("de_mirage");
  arr.push({ name: "I61测试点", u: 0.5, v: 0.5 });
  saveCalloutsForMap("de_mirage", arr);
  return { before, after };
}"""

JS_SYNC_PATCH = """async () => {
  const c = document.createElement("canvas"); c.width = c.height = 16;
  const ctx = c.getContext("2d"); ctx.fillStyle = "#369"; ctx.fillRect(0, 0, 16, 16);
  const blob = await new Promise(r => c.toBlob(r, "image/png"));
  const base = PLAYBOOK.entries.find(e => e.map === "de_mirage");
  // I63：这条会留在沙箱里过一遍真 build，id 必须合规矩（lint 的 id 规则按 地图-阵营-类型- 前缀）
  let id = base.id.replace(/-\\d+$/, "-97");
  while (PLAYBOOK.entries.some(e => e.id === id)) id = id.replace(/-(\\d+)$/, (m, n) => `-${+n + 1}`);
  await putIdbImage(`${id}/1-stand`, blob, "png");
  const ov = entryOverrides();
  ov.added = ov.added || []; ov.savedAt = ov.savedAt || {}; ov.written = ov.written || {};
  ov.added.push({ ...base, id, title: "I61 补写测试", images: [
    { slot: "1-stand", label: slotLabel("1-stand"), path: `idb:${id}/1-stand` }] });
  ov.savedAt[id] = "2020-01-01T00:00:00Z"; ov.written[id] = false;   // 比数据文件还旧的「未写盘」
  saveEntryOverrides(ov);
  applyEntryOverrides();
  const r = await syncAllPending(true);
  const mem = data.entries.find(x => x.id === id);
  const ov2 = entryOverrides();
  return { ok: r.ok, fail: r.fail, id, memPath: mem?.images?.[0]?.path,
           ovPath: (ov2.added.find(a => a.id === id))?.images?.[0]?.path,
           written: ov2.written[id] };
}"""

JS_AFTER_RELOAD = """(id) => {
  const ov = entryOverrides();
  const e = data.entries.find(x => x.id === id);
  return { written: ov.written?.[id], still: !!ov.added.find(a => a.id === id),
           retired: !!retiredStore().entries[id], shown: !!e,
           img: e?.images?.[0]?.path, rootPerm,
           badge: (() => { const b = document.getElementById("sync-badge");
                           return b && !b.hidden ? b.textContent : null; })() };
}"""

# I64：走真实界面在板上划一条动线（✍️ 划动线 → 点步骤卡 → 地图两点）。板对象是构建产物、没有 body 原文，
# 页面内保存原样把它写回文件——修之前文件里的 ## 要点会被清空，且写完不记账（顶栏一直挂「待写入」）。
JS_BOARD_LINE = """async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const board = data.tactics.find(t => (t.sections || []).length >= 2 && typeof t.body === "undefined");
  if (!board) return { skipped: true };
  board.roles = [{ name: "I64探针" }];                                   // 只改内存：划线要求步骤已指派角色
  board.timeline = [{ t: "1:30", role: 1, text: "I64 探针步骤" }];
  const before = { map: state.map, layer: state.mapLayer, tl: state.tlBoard, manage: state.manage };
  state.manage = true; document.body.classList.add("pb-manage");
  state.map = board.map; state.mapLayer = "timeline"; state.tlBoard = board.id; render();
  await sleep(350);
  try {
    document.querySelector("[data-tlline]").click();                     // ✍️ 划动线
    await sleep(250);
    const row = [...document.querySelectorAll(".tl-step")].find(r => r.textContent.includes("I64 探针步骤"));
    row.dispatchEvent(new MouseEvent("click", { bubbles: true }));        // 选中步骤卡（与真实点击同路径）
    await sleep(250);
    if (!(tlLineDraw && tlLineDraw.oi != null)) return { error: "步骤卡没选中", oi: tlLineDraw && tlLineDraw.oi };
    const el = document.querySelector(".map-card") || document.querySelector("#cards .card");
    const rect = document.querySelector("img.radar").getBoundingClientRect();
    for (const [u, v] of [[0.3, 0.3], [0.6, 0.55]]) {                     // 地图上点起点、终点
      el.dispatchEvent(new MouseEvent("click", { bubbles: true,
        clientX: rect.left + rect.width * u, clientY: rect.top + rect.height * v }));
      await sleep(200);
    }
    await sleep(600);                                                    // 等写盘的 promise 落定
    const ov = tacticOverrides();
    return { id: board.id, first: board.sections[0].title, n: board.sections.length,
             line: board.timeline[0].line || null, written: ov.written?.[board.id],
             pending: await pendingWorkCount() };
  } finally {
    state.manage = before.manage; if (!before.manage) document.body.classList.remove("pb-manage");
    state.map = before.map; state.mapLayer = before.layer; state.tlBoard = before.tl; render();
  }
}"""

# I63：重建数据后重开——此刻浏览器里只剩「已写盘的显示缓存」，文件里就是同一份内容
JS_BEFORE_REBUILD = """() => {
  const ov = entryOverrides(), cov = calloutsOverlay();
  return { edited: Object.keys(ov.edited || {}).length, added: (ov.added || []).length,
           callouts: Object.keys(cov).length,
           written: [...Object.values(ov.written || {}), ...Object.values(cov).map(s => s && s.written)],
           retired: Object.keys(retiredStore().entries).length
                    + Object.keys(retiredStore().callouts).length,
           builtAt: PLAYBOOK.builtAt, entries: PLAYBOOK.entries.length };
}"""

JS_AFTER_REBUILD = """(arg) => {
  const ov = entryOverrides(), cov = calloutsOverlay(), tov = tacticOverrides(), rst = retiredStore();
  const badge = document.getElementById("sync-badge");
  const board = PLAYBOOK.tactics.find(t => t.id === arg.board);
  return {
    builtAt: PLAYBOOK.builtAt,
    inData: arg.ids.filter(id => PLAYBOOK.entries.some(e => e.id === id)).length,   // 只存在于重建后数据里的条目
    boardSections: (board && board.sections || []).length,
    boardFirst: board && board.sections && board.sections[0] ? board.sections[0].title : null,
    available: PB_BRIDGE.available, rootPerm,
    left: Object.keys(ov.edited || {}).length + (ov.added || []).length + Object.keys(ov.savedAt || {}).length
        + Object.keys(cov).length + Object.keys(tov.edited || {}).length + (tov.added || []).length,
    retired: Object.keys(rst.entries).length + Object.keys(rst.callouts).length
           + Object.keys(rst.tactics || {}).length,
    badge: badge && !badge.hidden ? badge.textContent : null,
  };
}"""

JS_BADGE_HEAL = """async () => {
  // 模拟历史 bug 的残留态：句柄被顶掉、rootPerm 掉回 none，但还有没写盘的修改
  const e0 = PLAYBOOK.entries.find(e => e.map === "de_mirage");
  persistEntryEdits({ ...e0, notes: "I61 徽标补写" }, e0);
  rootDirHandle = null; rootPerm = "none";
  const pendingBefore = await pendingWorkCount();
  await onSyncBadgeClick();          // 用户点黄色徽标「一键补写」
  const ov = entryOverrides();
  return { pendingBefore, rootPerm, hasHandle: !!rootDirHandle,
           written: ov.written?.[e0.id], pendingAfter: await pendingWorkCount(), id: e0.id };
}"""


def run() -> tuple[bool, list[str]]:
    notes: list[str] = []
    try:
        scratch, mat = _make_scratch()
    except Exception as e:  # noqa: BLE001
        return False, [f"沙箱根目录建不出来：{e}"]
    port = token = proc = None
    try:
        port, token, proc = _bridge_params(scratch)
        if not port:
            return False, ["测试服务未能启动（可能是 Python 不可用，或端口被占用）"]

        def fail(msg):
            return False, [msg]

        def need(cond, msg):
            if not cond:
                raise AssertionError(msg)

        # ---- 1. 服务端 API ----
        try:
            ping = json.loads(_api(port, token, "/api/ping"))
            need(ping.get("ok"), "ping 失败")
            ents = json.loads(_api(port, token, "/api/fs/list?path=data/entries"))["entries"]
            need(len(ents) >= 50, f"条目列表过少：{len(ents)}")

            md = _api(port, token, "/api/fs/read?path=data/entries/" + urllib.parse.quote(ents[0]["name"]))
            need(md, "读取条目为空")

            probe_file = scratch / "build" / "_bridge_smoke" / "probe.txt"
            _api(port, token, "/api/fs/write?path=build/_bridge_smoke/probe.txt", b"hello-bridge")
            back = _api(port, token, "/api/fs/read?path=build/_bridge_smoke/probe.txt")
            need(back == b"hello-bridge", f"写读往返不一致：{back!r}")
            need(probe_file.exists(), "写盘未落到真实磁盘")
            _api(port, token, "/api/fs/remove?path=build/_bridge_smoke/probe.txt", b"")
            need(not probe_file.exists(), "删除未生效")

            # 越界 / 白名单外必须拒绝
            code = _api(port, token, "/api/fs/read?path=../../windows/win.ini", expect_error=True)
            need(code == 400, f"越界路径应 400，实际 {code}")
            code = _api(port, token, "/api/fs/write?path=tools/hacked.py", b"x", expect_error=True)
            need(code == 400, f"白名单外写应 400，实际 {code}")

            # I55：目录删除必须支持 recursive——归档流程是「先复制再整目录删源」
            probe_dir = scratch / "文件夹批量录入" / "_i55_archive_probe"
            probe_dir.mkdir(parents=True, exist_ok=True)
            for i in range(3):
                (probe_dir / f"img{i}.jpg").write_bytes(b"x" * 128)
            rel = urllib.parse.quote("文件夹批量录入/_i55_archive_probe", safe="/")
            code = _api(port, token, f"/api/fs/remove?path={rel}", b"", expect_error=True)
            need(code == 409, f"非空目录未带 recursive 应 409（保护语义），实际 {code}")
            need(probe_dir.exists(), "409 时目录不应被删")
            _api(port, token, f"/api/fs/remove?path={rel}&recursive=1", b"")
            need(not probe_dir.exists(), "recursive 删除非空目录应成功")

            # I57：端口上的服务若是「不同令牌」的旧实例，新进程不能静默复用
            import importlib.util
            spec = importlib.util.spec_from_file_location("pb_app_mod", str(APP))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            need(not mod._instance_alive(port, "totally-wrong-token"),
                 "不同令牌的实例不应被判定为可复用（否则新实例静默退出、页面永远 403）")
            need(mod._instance_alive(port, token), "同令牌实例应被判定为可复用")
        except AssertionError as e:
            return fail(str(e))

        # I58：桌面版走 http://127.0.0.1 打开页面，需要静态文件服务
        code, body, _ = _get(port, "/index.html")
        if code != 200 or b"<!DOCTYPE html" not in body[:200]:
            return fail(f"桌面版需要静态文件服务，取 /index.html 失败：{code}")
        code, body, _ = _get(port, "/assets/js/pb-bridge.js")
        if code != 200 or b"PB_BRIDGE" not in body:
            return fail(f"静态脚本读取失败：{code}")
        # I59：SVG 图标必须以 image/svg+xml 返回，否则 <img> 全部裂成占位
        code, _, hdrs = _get(port, "/assets/icons/icon-smoke.svg")
        if code != 200 or "svg" not in ((hdrs or {}).get("Content-Type") or ""):
            return fail(f"SVG 图标 Content-Type 应为 image/svg+xml，实际 {code} {(hdrs or {}).get('Content-Type')!r}")
        if _get(port, "/../tools/pb_app.py")[0] == 200:
            return fail("目录穿越不应被允许")
        if _get(port, "/tools/pb_app.py")[0] == 200:
            return fail(".py 源文件不应通过静态服务暴露")
        # 无 token 必须 403
        try:
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/ping"), timeout=10)
            return fail("无 token 请求竟被放行")
        except urllib.error.HTTPError as e:
            if e.code != 403:
                return fail(f"无 token 应 403，实际 {e.code}")

        # ---- 2. 浏览器端接管 ----
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            notes.append("playwright 缺失，跳过浏览器端验证")
            return True, notes

        edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
        kw = {"args": ["--no-first-run"]}
        if edge.exists():
            kw["executable_path"] = str(edge)   # 有 Edge 就用真 Chromium（与用户实际打开方式一致）
        file_url = (scratch / "index.html").as_uri()
        http_url = f"http://127.0.0.1:{port}/index.html"
        errs: list[str] = []

        def open_ctx(tmp):
            ctx = pw.chromium.launch_persistent_context(tmp, headless=True, **kw)
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            return ctx, pg

        with tempfile.TemporaryDirectory(prefix="pb_smoke_") as tmp:
            with sync_playwright() as pw:
                # ============ 桌面版同款：http://127.0.0.1 打开 ============
                ctx, page = open_ctx(tmp)
                try:
                    page.goto(f"{http_url}#pb-bridge={port}:{token}")
                    page.wait_for_load_state("domcontentloaded")
                    page.wait_for_timeout(2500)
                    st = page.evaluate("""() => ({
                        available: PB_BRIDGE.available, rootPerm, fsStatus,
                        hasHandle: !!rootDirHandle, hash: location.hash,
                        entries: (window.PLAYBOOK?.entries || []).length,
                        badge: (() => { const b = document.getElementById('bridge-badge');
                                        return b && !b.hidden ? b.textContent : null; })(),
                    })""")
                    need(st["available"] and st["rootPerm"] == "ready" and st["fsStatus"] == "ready",
                         f"页面未接管：{st}")
                    need(st["hasHandle"], "虚拟根句柄未挂上")
                    need(st["badge"] and "本地直连" in st["badge"], f"顶栏徽标未显示：{st['badge']!r}")
                    need(st["hash"], "地址栏令牌被抹掉了（会导致 F5 后要重新授权）")
                    need(st["entries"] >= 50, f"条目未渲染：{st['entries']}")

                    # I61：initRootHandle / initFsHandle 在直连下不得顶掉虚拟句柄
                    # （分拣台「全部导入」前正好调 initRootHandle——用户实测 68 条修改写不进硬盘的根因）
                    keep = page.evaluate("""async () => {
                        const b = { rootPerm, hasHandle: !!rootDirHandle, fsStatus, hasFs: !!fsHandle };
                        const r1 = await initRootHandle();
                        const m = { rootPerm, hasHandle: !!rootDirHandle };
                        await initFsHandle();
                        return { b, r1, m, fsStatus, hasFs: !!fsHandle };
                    }""")
                    need(keep["r1"] is True and keep["m"]["rootPerm"] == "ready" and keep["m"]["hasHandle"],
                         f"initRootHandle() 把直连句柄顶掉了（导入会只进浏览器暂存）：{keep}")
                    need(keep["fsStatus"] == "ready" and keep["hasFs"],
                         f"initFsHandle() 把直连报点句柄顶掉了：{keep}")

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
                    need(io["n"] >= 50, f"浏览器列目录异常：{io['n']}")
                    need(io["back"] == "# probe\n", f"浏览器写盘往返失败：{io['back']!r}")
                    need(not (scratch / "data" / "entries" / "_bridge_probe.md").exists(), "探针文件未清理")

                    # ---- I61：报点自动保存走直连（此前虚拟句柄缺 queryPermission，一写就报「自动保存失败」）----
                    co = page.evaluate(JS_CALL_OUTS)
                    need(co["before"]["fsStatus"] == "ready" and co["after"]["fsStatus"] == "ready"
                         and co["after"]["hasFs"], f"报点句柄在直连下应保持 ready：{co}")
                    page.wait_for_timeout(1600)   # 自动保存防抖 0.8s
                    co_file = scratch / "data" / "callouts.json"
                    co_ok = False
                    try:
                        co_ok = any(p.get("name") == "I61测试点" for p in json.loads(co_file.read_text(encoding="utf-8")).get("de_mirage", []))
                    except Exception:  # noqa: BLE001
                        co_ok = False
                    need(co_ok, "报点修改没有经直连写进 data/callouts.json")

                    # ---- I61：分拣台「全部导入」必须落盘（用户实测：导入成功但硬盘上什么都没有）----
                    imp = page.evaluate(JS_SORT_IMPORT, {"origin": mat["origin"], "target": mat["target"]})
                    need(not imp.get("error"), f"分拣台导入用例前置失败：{imp}")
                    need(imp["before"]["rootPerm"] == "ready", f"导入前应处于直连 ready：{imp['before']}")
                    need(imp["after"]["rootPerm"] == "ready" and imp["after"]["hasHandle"],
                         f"导入后直连句柄被顶掉（这一页之后的修改都会写不进硬盘）：{imp['after']}")
                    eid = imp["id"]
                    need(imp["written"] is True, f"导入的条目仍是「待写」（没写进 data/entries）：{imp}")
                    need(imp["pending"] == 0 and imp["idbLeft"] == 0,
                         f"导入后不应有待写修改/浏览器暂存图：pending={imp['pending']} idb={imp['idbLeft']}")
                    need(all(p.startswith(f"media/de_mirage/{eid}/") for p in imp["images"]) and len(imp["images"]) == 3,
                         f"导入条目的图片应指向 media/ 真路径：{imp['images']}")
                    md_file = scratch / "data" / "entries" / f"{eid}.md"
                    need(md_file.exists(), f"条目文件没落盘：{eid}.md")
                    need(f"origin: {mat['origin']}" in md_file.read_text(encoding="utf-8"), "条目文件内容不对（起点）")
                    for slot in ("1-stand.jpg", "2-aim.jpg", "4-result.jpg"):
                        need((scratch / "media" / "de_mirage" / eid / slot).exists(), f"图片没落盘：{slot}")
                    done_dir = scratch / "文件夹批量录入" / "已录入" / mat["group"]
                    need(done_dir.is_dir() and len(list(done_dir.glob("*.jpg"))) == 3, "素材归档失败（已录入/ 下应有 3 张原图）")
                    src_left = [p.name for p in (scratch / "文件夹批量录入" / mat["group"]).iterdir() if p.suffix.lower() == ".jpg"]
                    need(not src_left, f"素材源文件夹应已清空：{src_left}")

                    # ---- I61：补写图片后，新增条目的 idb: 路径要改回 media/（否则图显示占位到下次 build）----
                    sp = page.evaluate(JS_SYNC_PATCH)
                    sid = sp["id"]
                    need(sp["ok"] == 1 and sp["fail"] == 0, f"补写图片失败：{sp}")
                    need(sp["memPath"] == f"media/de_mirage/{sid}/1-stand.png",
                         f"内存里条目的图片路径没改回 media/：{sp['memPath']}")
                    need(sp["ovPath"] == f"media/de_mirage/{sid}/1-stand.png",
                         f"覆盖层 added 条目的图片路径没改回 media/：{sp['ovPath']}")
                    need((scratch / "media" / "de_mirage" / sid / "1-stand.png").exists(),
                         "补写的图片没落盘")

                    # ---- I53b：F5 刷新必须仍然直连 ----
                    # ---- I61：比数据文件还旧的「未写盘」修改，刷新时不得被归档，且要自动补写 ----
                    need(not (scratch / "data" / "entries" / f"{sid}.md").exists(), "前置：该条目此刻还没写盘")
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_timeout(2600)
                    need(page.evaluate("() => PB_BRIDGE.available && rootPerm === 'ready' && !!location.hash"),
                         "F5 刷新后直连丢失（会退回浏览器授权）")
                    ar = page.evaluate(JS_AFTER_RELOAD, sid)
                    need(ar["still"] and not ar["retired"], f"未写盘的修改刷新后被归档了（用户录入会「消失」）：{ar}")
                    need(ar["written"] is True and ar["shown"], f"刷新时应自动补写该条目：{ar}")
                    need((ar["img"] or "").startswith(f"media/de_mirage/{sid}/"), f"补写后图片路径异常：{ar['img']}")
                    need((scratch / "data" / "entries" / f"{sid}.md").exists(), "刷新后条目没有自动补写落盘")

                    # ---- I61：黄色徽标「一键补写」在句柄被顶掉的残留态下要自愈 ----
                    bh = page.evaluate(JS_BADGE_HEAL)
                    need(bh["pendingBefore"] >= 1, f"前置：应有待写修改：{bh}")
                    need(bh["rootPerm"] == "ready" and bh["hasHandle"], f"点徽标后没有把直连句柄挂回来：{bh}")
                    need(bh["written"] is True and bh["pendingAfter"] == 0, f"点徽标后没有补写盘：{bh}")
                    bh_file = scratch / "data" / "entries" / f"{bh['id']}.md"
                    need(bh_file.exists() and "I61 徽标补写" in bh_file.read_text(encoding="utf-8"),
                         "徽标补写的内容没落盘")

                    # ---- I64：页面内保存（划动线）不许把文件里的 ## 要点正文清空 ----
                    # （做 I63 时实证的老 bug：板对象是只有 sections、没有 body 的构建产物，原样写回 = 空正文）
                    bl = page.evaluate(JS_BOARD_LINE)
                    need(not bl.get("skipped"), f"前置：沙箱里应有一块带 ## 要点的板：{bl}")
                    need(not bl.get("error") and bl["line"] and bl["line"]["from"] and bl["line"]["to"],
                         f"走真实界面划动线没成功：{bl}")
                    board_file = scratch / "tactics" / f"{bl['id']}.md"
                    board_txt = board_file.read_text(encoding="utf-8")
                    # 点击坐标取整会让坐标差千分之几（0.3 → 0.2995），按容差比
                    lm = re.search(r"line: \{from: \[([\d.]+), ([\d.]+)\], to: \[([\d.]+), ([\d.]+)\]\}", board_txt)
                    need(lm and all(abs(float(a) - b) < 0.01 for a, b in
                                    zip(lm.groups(), [0.3, 0.3, 0.6, 0.55])),
                         f"页面内保存没有把动线写进文件：{(lm or 'no line')!r} {bl}")
                    need(board_txt.count("## ") >= 2 and f"## {bl['first']}" in board_txt,
                         f"页面内保存（划动线）把文件里的要点正文清空了（数据丢失）：{board_txt[-160:]!r}")
                    need(bl["written"] is True and bl["pending"] == 0,
                         f"页面内保存写盘成功后必须记账（否则顶栏一直挂「待写入」）：{bl}")

                    # ---- I63：用户原场景——录入落盘 → 重建数据 → 下次打开 ----
                    # （用户实拍：昨天没改任何东西，今天打开顶栏挂「20 条修改已搁置」。
                    #   根因 = 对账只看时间戳不看内容；这里把整条链路原样走一遍）
                    pre = page.evaluate(JS_BEFORE_REBUILD)
                    need(pre["edited"] >= 1 and pre["added"] >= 2 and pre["callouts"] >= 1 and pre["retired"] == 0
                         and all(w is True for w in pre["written"]),
                         f"前置：此刻浏览器里应只剩「已写盘的显示缓存」：{pre}")
                    ctx.close()
                    ctx = None
                    code, log = _rebuild_in_scratch(scratch)
                    need(code == 0, f"沙箱里重建数据失败（build 被 lint 拦下）：{log[-700:]}")
                    ctx, page = open_ctx(tmp)
                    page.goto(f"{http_url}#pb-bridge={port}:{token}")
                    page.wait_for_load_state("domcontentloaded")
                    page.wait_for_timeout(2600)
                    post = page.evaluate(JS_AFTER_REBUILD, {"ids": [eid, sid, bh["id"]], "board": bl["id"]})
                    need(post["available"] and post["rootPerm"] == "ready", f"重建后重开页面未直连：{post}")
                    need(post["builtAt"] != pre["builtAt"] and post["inData"] == 3,
                         f"重开的页面没用上重建后的数据（测试没测到点子上）：pre={pre} post={post}")
                    need(post["boardSections"] >= 2 and post["boardFirst"] == bl["first"],
                         f"重建后板上的要点正文丢了（页面内保存曾把文件正文清空）：{post}")
                    need(post["retired"] == 0 and post["left"] == 0 and not post["badge"],
                         f"重建数据后重开，与文件一致的副本被搁置/留下了（用户看到的「N 条修改已搁置」就是这个）：{post}")
                except AssertionError as e:
                    if ctx is not None:
                        ctx.close()
                    return fail(str(e))
                if ctx is not None:
                    ctx.close()

                # ============ 兜底方式：file:// 打开（一键启动.bat） ============
                ctx, page = open_ctx(tmp)
                try:
                    page.goto(f"{file_url}#pb-bridge={port}:{token}")
                    page.wait_for_load_state("domcontentloaded")
                    page.wait_for_timeout(2500)
                    st = page.evaluate("""() => ({
                        available: PB_BRIDGE.available, rootPerm, fsStatus, hash: location.hash })""")
                    need(st["available"] and st["rootPerm"] == "ready" and st["fsStatus"] == "ready",
                         f"file:// 页面未接管：{st}")
                    # I53b：无 hash 打开时靠 localStorage 配置恢复
                    page.goto(file_url)
                    page.wait_for_load_state("domcontentloaded")
                    page.wait_for_timeout(2200)
                    restored = page.evaluate("""() => ({ available: PB_BRIDGE.available, hash: location.hash })""")
                    need(restored["available"], f"无 hash 时应靠本浏览器配置恢复直连：{restored}")
                    need(restored["hash"], "恢复后应把 hash 补回来")
                except AssertionError as e:
                    ctx.close()
                    return fail(str(e))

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
                                    return b && !b.hidden ? b.textContent : null; })() })""")
                ctx.close()
                if down["available"]:
                    return fail("服务已停却仍报直连")
                if not down["badge"] or "重连" not in down["badge"]:
                    return fail(f"断开后顶栏应显示「重连」：{down['badge']!r}")

        if errs:
            return False, [f"页面报错：{errs[:3]}"]

        notes.append(f"条目 {len(ents)} / 桌面版 http 直连：分拣台导入落盘+归档、报点自动保存、补写改路径、"
                     f"刷新不归档未写盘修改、徽标自愈、重建数据后重开不搁置已落盘副本、页面内保存不清空板正文；file:// 续连 + 断线可重连 OK")
        return True, notes
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
        # 沙箱整体删除；用户项目里的 .pb-bridge-port / .pb-bridge-token 一个都不碰
        # （端口文件是桌面版「找回正在跑的实例」的依据，令牌是页面认服务的凭据）
        shutil.rmtree(scratch, ignore_errors=True)


def main() -> int:
    ok, notes = run()
    for n in notes:
        print(("  NOTE  " if ok else "  FAIL  ") + n)
    print("bridge_smoke:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
