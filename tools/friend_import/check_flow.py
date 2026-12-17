# -*- coding: utf-8 -*-
"""模拟朋友的使用动线：从解压出来的核对包打开 index.html，逐张点进地图核对页，
确认页面能开、缩略图都加载、报点位置图在、没有控制台报错，再返回入口页。
用法：python -X utf8 check_flow.py <解压出来的目录（里面有 index.html 的那层）>（需要 Playwright）"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(sys.argv[1]).resolve()
errors, bad = [], 0
with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 1800})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto((root / "index.html").as_uri())
    pg.wait_for_load_state("load")
    links = pg.evaluate("() => [...document.querySelectorAll('a.map')].map(a => a.getAttribute('href'))")
    print("入口页上的地图：", len(links))
    assert links, "入口页没有任何地图链接"
    for href in links:
        assert (root / href).is_file(), f"链接指向的页面不存在：{href}"
        pg.click(f"a.map[href='{href}']")
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(600)
        stats = pg.inner_text("#stats")
        pg.click("#f-all")
        pg.wait_for_timeout(300)
        h = pg.evaluate("() => document.body.scrollHeight")
        for y in range(0, h, 1500):
            pg.evaluate("(y) => window.scrollTo(0, y)", y)
            pg.wait_for_timeout(60)
        pg.wait_for_timeout(900)
        broken = pg.evaluate("() => [...document.images].filter(i => i.getAttribute('src') && (!i.complete || i.naturalWidth === 0)).length")
        n_img = pg.evaluate("() => document.images.length")
        radar = pg.get_attribute("#radar-link", "href")
        assert (root / radar).is_file(), f"报点位置图不存在：{radar}"
        print(f"   {href}：{stats}｜缩略图 {n_img} 张，加载失败 {broken}")
        bad += broken
        pg.go_back()
        pg.wait_for_load_state("load")
    b.close()
print("console/页面错误：", errors or "无", "｜加载失败缩略图合计：", bad)
sys.exit(1 if errors or bad else 0)
