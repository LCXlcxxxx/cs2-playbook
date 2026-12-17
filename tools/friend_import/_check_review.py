# -*- coding: utf-8 -*-
"""核对页自测：真实浏览器打开 file:// 页面，查 console 错误、截图、模拟改动与导出；便携包页面另查目录链接 / 报点位置图 / 选原图按钮 / 点图放大。
用法：python -X utf8 _check_review.py <页面> <输出目录>（需要 Playwright；输出目录里的截图看完就删）"""
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1440, "height": 2560}, accept_downloads=True)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(PAGE.as_uri())
    page.wait_for_load_state("load")
    page.wait_for_timeout(800)
    stats = page.inner_text("#stats")
    print("统计：", stats)
    n_cards = page.evaluate("() => document.querySelectorAll('.card').length")
    print("默认（只看有疑问）显示卡片：", n_cards)
    # 署名：默认用清单里的作者；早期存档里存的默认值不算用户改过；亲手改过的才沿用
    meta = json.loads(page.evaluate("() => document.getElementById('data').textContent"))
    key = "pb-friend-review-" + meta["map"]
    assert page.input_value("#creator") == meta["creator"], "署名应默认用清单里的作者"
    if meta.get("creatorUrl"):   # 清单里有出处主页时，署名旁边要能点过去
        assert page.is_visible("#creator-link") and page.get_attribute("#creator-link", "href") == meta["creatorUrl"], "应显示出处主页链接"
    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [key, json.dumps({"v": 1, "rows": {}, "creator": "朋友", "overall": ""})])
    page.reload()
    page.wait_for_load_state("load")
    assert page.input_value("#creator") == meta["creator"], "旧存档里的默认署名不该盖掉清单作者"
    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [key, json.dumps({"v": 1, "rows": {}, "creator": "某某", "creatorSet": True})])
    page.reload()
    page.wait_for_load_state("load")
    assert page.input_value("#creator") == "某某", "用户亲手改过的署名应保留"
    page.evaluate("k => localStorage.removeItem(k)", key)
    page.reload()
    page.wait_for_load_state("load")
    page.wait_for_timeout(800)
    print("默认署名：", page.input_value("#creator"))
    if meta.get("portable"):   # 便携包（发给朋友的）：不带本机路径，有目录链接 / 报点位置图 / 选原图按钮，点图片放大看小图
        assert page.is_visible("#home") and page.get_attribute("#home", "href") == "index.html", "便携包应有返回目录的链接"
        assert page.is_visible("#radar-link") and page.get_attribute("#radar-link", "href") == meta["radar"], "便携包应有报点位置图链接"
        assert page.is_visible("#pick"), "便携包在 Chromium 里应显示『选择我的原图文件夹』"
        assert "打开这个文件夹的原图" not in page.inner_text("body"), "便携包不该有打开本机文件夹的链接"
        assert all(not e["folderUri"] and all(not i["orig"] and i["rel"] for i in e["images"]) for e in meta["rows"]), "便携包不该带本机路径"
        page.click(".card .pics a[data-pic]")
        page.wait_for_timeout(200)
        assert page.is_visible("#lb"), "点图片应放大"
        page.keyboard.press("Escape")
        page.wait_for_timeout(100)
        assert not page.is_visible("#lb"), "Esc 应关闭放大图"
        print("便携包：目录链接 / 报点位置图 / 选原图按钮 / 点图放大 都正常")
    # 图片是否都加载（懒加载：逐屏滚动到位再数）
    height = page.evaluate("() => document.body.scrollHeight")
    for y in range(0, height, 1200):
        page.evaluate("(y) => window.scrollTo(0, y)", y)
        page.wait_for_timeout(120)
    page.wait_for_timeout(1200)
    broken = page.evaluate("() => [...document.images].filter(i => i.getAttribute('src') && (!i.complete || i.naturalWidth === 0)).map(i => i.getAttribute('src'))")
    print("加载失败的缩略图：", len(broken), broken[:3])
    n_imgs = page.evaluate("() => document.images.length")
    print("页面上的缩略图：", n_imgs)
    assert n_imgs > 0, "只看有疑问视图下应有缩略图"
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / "portrait_flag.png"), clip={"x": 0, "y": 0, "width": 1440, "height": 1500})

    # 改动：第一条的阵营改成 CT → 标题自动跟着变；勾「已确认」→ 变绿但先不消失，待看数减一
    first = page.evaluate("""() => { const c = document.querySelector('.card');
        return { id: c.dataset.id, side: c.querySelector("select[data-k='side']").value, title: c.querySelector('[data-k="title"]').value }; }""")
    new_side = "T" if first["side"] == "CT" else "CT"       # 改成相反的阵营，标题才会跟着变
    page.select_option(".card select[data-k='side']", new_side)
    after = page.evaluate("""() => { const c = document.querySelector('.card');
        return { title: c.querySelector('[data-k="title"]').value, edit: c.classList.contains('edit') }; }""")
    print("改阵营：", first, "->", after)
    assert after["title"].startswith(new_side + " ") and after["edit"], "改阵营后标题应自动重排"
    page.click(".card .conf")
    page.wait_for_timeout(250)
    st = page.evaluate("""() => { const c = document.querySelector('.card');
        return { ok: c.classList.contains('ok'), cards: document.querySelectorAll('.card').length, stats: document.getElementById('stats').textContent }; }""")
    print("勾已确认后：", st)
    pending = lambda s: int(re.search(r"有疑问 (\d+) 颗待看", s).group(1))
    assert st["ok"] and st["cards"] == n_cards and pending(st["stats"]) == pending(stats) - 1, "勾完应变绿、不消失、待看数减一"
    # 手动改标题 → 之后改字段不应覆盖
    page.fill(".card input[data-k='title']", "手改的标题")
    page.select_option(".card select[data-k='type']", "he")
    t = page.evaluate("() => document.querySelector('.card input[data-k=\\'title\\']').value")
    assert t == "手改的标题", f"手动改过的标题不该被覆盖：{t}"
    # 全部视图
    page.click("#f-all")
    page.wait_for_timeout(300)
    print("『全部』卡片数：", page.evaluate("() => document.querySelectorAll('.card').length"))
    page.screenshot(path=str(OUT / "portrait_all.png"), clip={"x": 0, "y": 0, "width": 1440, "height": 1500})
    # 落点提示（在刚才改过的那张卡片上试）
    sel = f".card[data-id='{first['id']}']"
    page.fill(sel + " input[data-k='origin']", "不存在的地名")
    hint = page.inner_text(sel + " [data-hint='origin']")
    print("起点不在报点表时的提示：", hint)
    assert "不存在的地名" in hint
    # 刷新后改动还在
    page.reload()
    page.wait_for_load_state("load")
    page.click("#f-all")
    page.wait_for_timeout(300)
    kept = page.evaluate("""(id) => { const c = document.querySelector(`.card[data-id="${id}"]`);
        return [c.querySelector('[data-k=\\'title\\']').value, c.querySelector('[data-k=\\'origin\\']').value, c.classList.contains('ok')]; }""", first["id"])
    print("刷新后仍保留：", kept)
    assert kept == ["手改的标题", "不存在的地名", True], "刷新后改动应保留"
    # 导出
    page.fill("#creator", "测试署名")
    with page.expect_download() as dl:
        page.click("#export")
    d = dl.value
    data = json.loads(Path(d.path()).read_text(encoding="utf-8"))
    print("导出文件名：", d.suggested_filename, "｜条数：", len(data["entries"]), "｜署名：", data["creator"])
    e0 = next(e for e in data["entries"] if e["id"] == first["id"])
    print("导出的第一条：", {k: e0[k] for k in ("id", "side", "type", "title", "origin", "confirmed", "include")})
    assert e0["side"] == new_side and e0["type"] == "he" and e0["title"] == "手改的标题" and e0["confirmed"] is True
    assert all("images" not in e and "folderUri" not in e for e in data["entries"])
    assert data["creatorUrl"] == (meta.get("creatorUrl") or ""), "导出结果应带上出处主页"
    # 恢复初始
    page.on("dialog", lambda m: m.accept())
    page.click("#reset")
    page.wait_for_load_state("load")
    page.wait_for_timeout(400)
    print("恢复初始后统计：", page.inner_text("#stats"))
    # 横屏
    page.set_viewport_size({"width": 2560, "height": 1440})
    page.click("#f-all")
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / "landscape_all.png"), clip={"x": 0, "y": 0, "width": 2560, "height": 1440})
    ctx.close()
    browser.close()
print("console/页面错误：", errors or "无")
sys.exit(1 if errors or broken else 0)
