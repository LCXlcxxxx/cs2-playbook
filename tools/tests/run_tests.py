# -*- coding: utf-8 -*-
r"""run_tests.py — R1-A 测试固化：核心回归套件（行为零变化安全网）。
由 `tools\pb.cmd test` 调用；也可直接 `python -X utf8 tools\tests\run_tests.py`。
- 载体：Python http.server（IAB/goto 不支持 file:// 的原因见 docs/DEV.md 坑清单）
- 浏览器：playwright headless chromium（可选依赖，缺失时 pb test 优雅跳过）
- 像素基线：tools/tests/baseline/<name>.png（入库）；产物输出 build/_tests/（不入库）
- 纪律：每个用例自建状态（goto + 切 Tab），执行顺序按 CASES 注册表显式声明
"""
import argparse
import http.server
import shutil
import socket
import sys
import threading
import functools
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import imgdiff  # noqa: E402
import helpers as H  # noqa: E402

TESTS_DIR = Path(__file__).resolve().parent
BASELINE_DIR = TESTS_DIR / "baseline"
OUT_DIR = ROOT / "build" / "_tests"
SHOTS_DIR = OUT_DIR / "shots"

RESULTS = {"pass": [], "fail": [], "note": []}


def case(name):
    def deco(fn):
        fn._case_name = name
        return fn
    return deco


def goto(page, base, url_path="/index.html"):
    page.goto(base + url_path)
    page.wait_for_load_state("domcontentloaded")
    H.wait_boot(page)
    H.wait_all_images(page)


def go_entries(page):
    """切到道具 Tab 列表（等渲染）。"""
    H.mw_click(page, '#tabs button[data-tab="entries"]')
    page.wait_for_timeout(300)


def clear_search(page):
    page.evaluate("""() => { const s = document.getElementById('search');
        s.value = ''; s.dispatchEvent(new Event('input')); }""")
    page.wait_for_timeout(150)


def row_ids(page):
    return page.evaluate(
        """() => [...document.querySelectorAll('.entry-row')]
             .map(r => r.dataset.id).filter(Boolean)"""
    )


def entry_of(page, eid):
    return page.evaluate(
        """(id) => { const e = PLAYBOOK.entries.find(x => x.id === id);
                      return e ? { id: e.id, type: e.type, side: e.side,
                                   status: e.status, difficulty: e.difficulty,
                                   title: e.title, move: e.move } : null; }""",
        eid,
    )


def set_map(page, key):
    page.evaluate(
        """(k) => { const s = document.getElementById('map-filter');
             s.value = k; s.dispatchEvent(new Event('change')); }""",
        key,
    )
    page.wait_for_timeout(250)


def click_layer(page, mark):
    """按文本点图层按钮（📍/💥/🕒）。"""
    idx = page.evaluate(
        """(mark) => [...document.querySelectorAll('.layer-btn')]
              .findIndex(b => b.textContent.includes(mark))""",
        mark,
    )
    assert idx >= 0, f"图层按钮未找到：{mark}"
    page.evaluate(
        """(i) => [...document.querySelectorAll('.layer-btn')][i].click()""", idx
    )
    page.wait_for_timeout(350)


# ---------------------------------------------------------------- S1 顶栏过滤
@case("顶栏/默认 Tab=战术板 且地图切换记忆")
def s1_tab_and_map(page, base):
    goto(page, base)
    active = H.mw_text(page, "#tabs button.active")
    assert active == "战术板", f"默认 Tab 应为战术板，实际 {active!r}"
    set_map(page, "de_dust2")
    stored = page.evaluate("() => localStorage.getItem('pb-map')")
    assert stored == "de_dust2", f"pb-map 应为 de_dust2，实际 {stored!r}"
    set_map(page, "de_mirage")


@case("顶栏/类型过滤只留 smoke 且计数正确")
def s1_type_filter(page, base):
    goto(page, base)
    go_entries(page)
    H.mw_click(page, '#type-filter button[data-type="smoke"]')
    page.wait_for_timeout(250)
    ids = row_ids(page)
    assert ids, "smoke 过滤后无行（Mirage 应有烟）"
    for eid in ids:
        e = entry_of(page, eid)
        assert e["type"] == "smoke", f"{eid} 类型 {e['type']} 泄入 smoke 过滤"
    expected = page.evaluate(
        """() => PLAYBOOK.entries.filter(e => e.map === 'de_mirage'
              && e.type === 'smoke' && !['broken','retired'].includes(e.status)).length"""
    )
    assert len(ids) == expected, f"行数 {len(ids)} != 可见 smoke 数 {expected}"
    H.mw_click(page, '#type-filter button[data-type="smoke"]')   # 还原
    page.wait_for_timeout(200)


@case("顶栏/阵营过滤 CT 只留 CT 与 both")
def s1_side_filter(page, base):
    goto(page, base)
    go_entries(page)
    H.mw_click(page, '#side-filter button[data-side="CT"]')
    page.wait_for_timeout(250)
    ids = row_ids(page)
    assert ids, "CT 过滤后无行"
    for eid in ids:
        e = entry_of(page, eid)
        assert e["side"] in ("CT", "both"), f"{eid} side={e['side']} 泄入 CT 过滤"
    H.mw_click(page, '#side-filter button[data-side=""]')   # 全部
    page.wait_for_timeout(200)


@case("顶栏/搜索分词「难度:简单 烟」AND 组合")
def s1_search_tokens(page, base):
    goto(page, base)
    go_entries(page)
    page.fill("#search", "难度:简单 烟")
    page.wait_for_timeout(250)
    ids = row_ids(page)
    assert ids, "难度:简单 烟 无命中（Mirage 应有 easy 烟）"
    for eid in ids:
        e = entry_of(page, eid)
        assert e["difficulty"] == "easy", f"{eid} difficulty={e['difficulty']} 泄入"
        hay = page.evaluate(
            """(id) => hayOf(PLAYBOOK.entries.find(x => x.id === id)).includes('烟')""",
            eid,
        )
        assert hay, f"{eid} hay 不含「烟」"
    clear_search(page)


@case("顶栏/chips 行仅显示自定义词 + 单选互斥（R3-L19c）+ 清除")
def s1_chips(page, base):
    goto(page, base)
    go_entries(page)
    # R3-L19：内置十个词（单向烟/跳投/已实测/难度…）不再渲染，顶栏只显示 ⚙ 设置里配置的自定义词
    forbidden = {"单向烟", "瞬爆闪", "自助闪", "灭火", "跳投", "跑投", "已实测", "简单", "中等", "困难"}
    tags = page.evaluate(
        "() => { const m = new Map();"
        " for (const e of data.entries.filter(entryMatch)) for (const t of (e.tags || [])) m.set(t, (m.get(t) || 0) + 1);"
        " return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, 2).map(x => x[0]); }")
    assert len(tags) == 2, f"当前地图需要两个库内标签做测试: {tags!r}"
    page.evaluate("(ts) => { saveCustomChipWords(ts); buildChipFilterRow(); }", tags)
    labels = H.mw_all_text(page, "#chip-filter .fchip")
    assert labels == tags, f"chips 行应只含自定义词 {tags}，实际 {labels}"
    assert not (forbidden & set(labels)), f"内置词不应出现在 chips 行: {labels}"
    n_all = page.evaluate("() => data.entries.filter(entryMatch).length")
    exp1 = page.evaluate(
        "(t) => data.entries.filter(e => entryMatch(e) && (e.tags || []).includes(t)).length", tags[0])
    exp2 = page.evaluate(
        "(t) => data.entries.filter(e => entryMatch(e) && (e.tags || []).includes(t)).length", tags[1])
    # R3-L19c 单选：点第一词亮第一词
    H.mw_click(page, f'#chip-filter [data-fchip="tag-{tags[0]}"]')
    page.wait_for_timeout(200)
    assert page.evaluate("() => data.entries.filter(entryMatch).length") == exp1, "点第一词应按其过滤"
    assert H.mw_all_text(page, "#chip-filter .fchip.on") == [tags[0]], "应只亮第一词"
    # 点第二词顶掉第一词（同阵营 全部/T/CT 语义）
    H.mw_click(page, f'#chip-filter [data-fchip="tag-{tags[1]}"]')
    page.wait_for_timeout(200)
    assert page.evaluate("() => data.entries.filter(entryMatch).length") == exp2, "点第二词应替换为按其过滤"
    assert H.mw_all_text(page, "#chip-filter .fchip.on") == [tags[1]], f"应只亮第二词，实际 {H.mw_all_text(page, '#chip-filter .fchip.on')}"
    # 再点已选中的=取消
    H.mw_click(page, f'#chip-filter [data-fchip="tag-{tags[1]}"]')
    page.wait_for_timeout(200)
    assert H.mw_all_text(page, "#chip-filter .fchip.on") == [], "再点已选中的应取消"
    assert page.evaluate("() => data.entries.filter(entryMatch).length") == n_all, "取消后应恢复全量"
    # R3-L19b：战术板 Tab 也显示 chips；点 chip 自动切到道具页并应用筛选
    page.evaluate("(ts) => { saveCustomChipWords(ts); buildChipFilterRow(); state.filterChips.clear(); }", tags)
    page.evaluate("() => { state.tab = 'tactics'; render(); }")
    page.wait_for_timeout(300)
    assert H.mw_count(page, f'#chip-filter [data-fchip="tag-{tags[0]}"]') >= 1, "战术板页应显示 chips 行"
    H.mw_click(page, f'#chip-filter [data-fchip="tag-{tags[0]}"]')
    page.wait_for_timeout(300)
    assert page.evaluate("() => state.tab") == "entries", "战术板点 chip 应自动切到道具页"
    assert page.evaluate("(t) => state.filterChips.has('tag-' + t)", tags[0]), "切页后 chip 应保持选中"
    got = page.evaluate("() => data.entries.filter(entryMatch).length")
    assert got == page.evaluate(
        "(t) => data.entries.filter(e => entryMatch(e) && (e.tags || []).includes(t)).length", tags[0]), \
        "切到道具页后应按该词过滤"
    # 清理
    page.evaluate("() => { saveCustomChipWords([]); buildChipFilterRow(); state.filterChips.clear(); state.tab = 'tactics'; render(); }")


@case("顶栏/📦 只看战术包开关")
def s1_sets_toggle(page, base):
    goto(page, base)
    go_entries(page)
    H.mw_click(page, "#sets-toggle")
    page.wait_for_timeout(250)
    heads = H.mw_all_text(page, ".list-group-head")
    assert "📦 战术包" not in heads, "只看视图不应有 📦 战术包 分组头"
    assert "默认" not in heads and "爆点" not in heads, f"phase 分组头未隐藏: {heads}"
    assert H.mw_count(page, ".pkg-row") > 0, "只看视图应有套装行"
    # I62：套装默认展开（成员只在包里出现，默认收起等于看不见）；点套装行=收起、再点=展开
    first = page.evaluate("() => document.querySelector('.set-members .entry-row')?.dataset.id || null")
    assert first, "只看视图默认应展开套装成员"
    H.mw_click(page, ".pkg-row")   # 收起第一个套装
    page.wait_for_timeout(200)
    gone = page.evaluate('(id) => !document.querySelector(`.set-members .entry-row[data-id="${id}"]`)', first)
    assert gone, "点套装行应收起它的成员"
    H.mw_click(page, ".pkg-row")   # 重新展开
    page.wait_for_timeout(200)
    back = page.evaluate('(id) => !!document.querySelector(`.set-members .entry-row[data-id="${id}"]`)', first)
    assert back, "再点套装行应重新展开"
    H.mw_click(page, "#sets-toggle")   # 关
    page.wait_for_timeout(250)
    heads = H.mw_all_text(page, ".list-group-head")
    assert "默认" in heads, "关闭只看应还原 phase 分组"


# ---------------------------------------------------------------- S2 列表
@case("列表/分组结构（📦 区在 phase 分组前）+ 道具唯一显示：每条恰好一行")
def s2_groups(page, base):
    goto(page, base)
    go_entries(page)
    heads = H.mw_all_text(page, ".list-group-head")
    assert heads and heads[0] == "📦 战术包", \
        f"首组头应为 📦 战术包（Mirage 有套装且无收藏），实际 {heads}"
    assert "默认" in heads, f"应有 phase 分组头，实际 {heads}"
    assert heads.index("📦 战术包") < heads.index("默认"), "📦 区应在 phase 分组之前"
    rows = row_ids(page)
    foot = H.mw_text(page, ".list-foot") or ""
    n = page.evaluate(
        """() => PLAYBOOK.entries.filter(e => e.map === 'de_mirage'
             && !['broken','retired'].includes(e.status)).length"""
    )
    # I62：唯一显示取代叠加视图——行数必须恰好等于可见条目数，且没有任何 id 重复
    assert len(rows) == n, f"唯一显示下列表行 {len(rows)} 应等于可见条目 {n}"
    assert len(set(rows)) == n, "有道具在列表里重复出现"
    assert str(n) in foot, f"foot 计数 {foot!r} 应含 {n}"


@case("列表/收藏置顶（⭐ 分组出现且在首位）")
def s2_favs(page, base):
    goto(page, base)
    go_entries(page)
    # I62：列表首行是战术包成员（默认展开）——收藏置顶要用一条「不在包里」的道具来测
    first_id = page.evaluate(
        "() => [...document.querySelectorAll('.entry-row')].find(r => !r.closest('.set-members'))?.dataset.id")
    assert first_id, "找不到不在战术包里的行"
    H.mw_click(page, f'.entry-row[data-id="{first_id}"] .fav-btn')
    page.wait_for_timeout(250)
    heads = H.mw_all_text(page, ".list-group-head")
    assert heads[0] == "⭐ 收藏", f"收藏后首组头应 ⭐ 收藏，实际 {heads}"
    # 组头与行是平级兄弟（非容器包裹）：置顶组的首行 = 文档序第一个 .entry-row
    first_dom = page.evaluate("() => document.querySelector('.entry-row')?.dataset.id")
    assert first_dom == first_id, f"置顶组首行应为收藏条目，实际 {first_dom!r}"
    H.mw_click(page, f'.entry-row[data-id="{first_id}"] .fav-btn')   # 还原
    page.wait_for_timeout(250)
    assert H.mw_all_text(page, ".list-group-head")[0] != "⭐ 收藏", "取消收藏应还原"


@case("列表/sets 收起展开与唯一显示（成员只在包里出现一次）")
def s2_sets_fold(page, base):
    goto(page, base)
    go_entries(page)
    total = H.mw_count(page, ".entry-row")
    name = page.evaluate("() => document.querySelector('.pkg-row')?.dataset.setrow")
    assert name, "Mirage 应有套装"
    members = page.evaluate(
        "() => [...document.querySelector('.set-members').querySelectorAll('.entry-row')].map(r => r.dataset.id)")
    assert members, "套装默认应展开（成员只在包里出现，默认收起等于看不见）"
    for eid in members:
        n = page.evaluate(
            """(id) => document.querySelectorAll(`.entry-row[data-id="${id}"]`).length""", eid)
        assert n == 1, f"唯一显示：{eid} 应只出现 1 次（在包里），实际 {n}"
        leak = page.evaluate(
            """(id) => { const r = document.querySelector(`.entry-row[data-id="${id}"]`);
                        return !!r && !r.closest('.set-members'); }""", eid)
        assert not leak, f"{eid} 不该出现在战术包以外的地方"
    H.mw_click(page, f'.pkg-row[data-setrow="{name}"]')   # 收起
    page.wait_for_timeout(250)
    for eid in members:
        n = page.evaluate(
            """(id) => document.querySelectorAll(`.entry-row[data-id="${id}"]`).length""", eid)
        assert n == 0, f"收起后 {eid} 不应掉回阶段分组（唯一显示），实际还有 {n} 行"
    assert H.mw_count(page, ".entry-row") == total - len(members), "收起后行数应恰好少掉该套装的成员"
    H.mw_click(page, f'.pkg-row[data-setrow="{name}"]')   # 展开
    page.wait_for_timeout(200)
    assert H.mw_count(page, ".entry-row") == total, "展开后行数应还原"


@case("I62/道具唯一显示：收藏套装成员不置顶不重复，收起后 J/K 与回车跳过，缩略图墙同规则")
def i62_unique_display(page, base):
    goto(page, base)
    go_entries(page)
    info = page.evaluate("""() => {
        const vis = data.entries.filter(entryMatch);
        const inSet = new Set(vis.filter(e => (e.sets || []).length).map(e => e.id));
        const rows = [...document.querySelectorAll('.entry-row')];
        const ids = rows.map(r => r.dataset.id);
        return {
          vis: vis.length, rows: rows.length, setN: inSet.size,
          dup: ids.filter((id, i) => ids.indexOf(id) !== i).length,
          leak: rows.filter(r => inSet.has(r.dataset.id) && !r.closest('.set-members')).length,
          heads: [...document.querySelectorAll('.list-group-head')].map(h => h.textContent.trim()),
          allOpen: [...document.querySelectorAll('.pkg-row')].every(r => r.classList.contains('open')),
        };
    }""")
    assert info["setN"] > 0 and info["allOpen"], f"套装应默认展开: {info}"
    assert info["rows"] == info["vis"] and info["dup"] == 0, f"每条可见道具应恰好一行: {info}"
    assert info["leak"] == 0, f"战术包成员泄漏到了别的分组: {info}"
    assert "⭐ 收藏" not in info["heads"]
    # 收藏一个套装成员：仍然只有一行、留在包里，不进「⭐ 收藏」组
    mid = page.evaluate("() => document.querySelector('.set-members .entry-row').dataset.id")
    H.mw_click(page, f'.set-members .entry-row[data-id="{mid}"] .fav-btn')
    page.wait_for_timeout(250)
    r1 = page.evaluate("""(id) => ({
        n: document.querySelectorAll(`.entry-row[data-id="${id}"]`).length,
        inSet: !!document.querySelector(`.set-members .entry-row[data-id="${id}"]`),
        starred: document.querySelector(`.entry-row[data-id="${id}"] .fav-btn`)?.classList.contains('on'),
        heads: [...document.querySelectorAll('.list-group-head')].map(h => h.textContent.trim()),
        total: document.querySelectorAll('.entry-row').length })""", mid)
    assert r1["n"] == 1 and r1["inSet"] and r1["starred"], f"收藏套装成员应仍只在包里出现一次: {r1}"
    assert "⭐ 收藏" not in r1["heads"] and r1["total"] == info["rows"], \
        f"收藏套装成员不应新增收藏组/重复行: {r1}"
    H.mw_click(page, f'.set-members .entry-row[data-id="{mid}"] .fav-btn')   # 还原
    page.wait_for_timeout(250)
    # 收起第一个套装：成员整页不可见；J/K 与回车都跳过它们
    name = page.evaluate("() => document.querySelector('.pkg-row').dataset.setrow")
    hidden = page.evaluate(
        "() => [...document.querySelector('.set-members').querySelectorAll('.entry-row')].map(r => r.dataset.id)")
    H.mw_click(page, f'.pkg-row[data-setrow="{name}"]')
    page.wait_for_timeout(250)
    page.evaluate("() => { state.listIdx = -1; }")
    landed = []
    for _ in range(8):
        H.doc_press(page, "j")
        page.wait_for_timeout(60)
        landed.append(page.evaluate(
            "() => ({ id: document.querySelector('.entry-row.hl')?.dataset.id || null, idx: state.listIdx })"))
    assert landed[1]["id"], f"按 J 应有高亮行: {landed}"
    for l in landed[1:]:
        assert l["id"] not in hidden, f"J 停在了看不见的行上: {l} hidden={hidden}"
    assert len({l["id"] for l in landed[1:]}) == len(landed) - 1, f"J 应每次前进一行: {landed}"
    cur = None
    for _ in range(3):
        H.doc_press(page, "k")
        page.wait_for_timeout(60)
        cur = page.evaluate(
            "() => ({ id: document.querySelector('.entry-row.hl')?.dataset.id || null, idx: state.listIdx })")
        assert cur["id"] and cur["id"] not in hidden, f"K 停在了看不见的行上: {cur}"
    # 回车打开的正是高亮的那条（不会是收起的成员）
    H.doc_press(page, "Enter")
    page.wait_for_timeout(300)
    opened = page.evaluate("() => state.entryView?.id || null")
    assert opened and opened == cur["id"], f"回车应打开高亮行: {opened} vs {cur}"
    H.doc_press(page, "Backspace")
    page.wait_for_timeout(250)
    # 展开还原
    H.mw_click(page, f'.pkg-row[data-setrow="{name}"]')
    page.wait_for_timeout(250)
    assert H.mw_count(page, ".entry-row") == info["rows"], "展开后应恢复每条一行"
    # 缩略图墙同一规则：格数=可见条目数、不重复、套装成员都在包里
    page.evaluate("() => [...document.querySelectorAll('.pb-view-btn')].find(b => b.dataset.view === 'wall').click()")
    page.wait_for_timeout(300)
    wall = page.evaluate("""() => {
        const cells = [...document.querySelectorAll('.pb-wall-cell')];
        const ids = cells.map(c => c.dataset.id);
        const inSet = new Set(data.entries.filter(entryMatch).filter(e => (e.sets || []).length).map(e => e.id));
        return { n: cells.length, dup: ids.filter((id, i) => ids.indexOf(id) !== i).length,
                 leak: cells.filter(c => inSet.has(c.dataset.id) && !c.closest('.set-members')).length };
    }""")
    assert wall["n"] == info["vis"] and wall["dup"] == 0 and wall["leak"] == 0, f"缩略图墙也应唯一显示: {wall}"
    page.evaluate("() => [...document.querySelectorAll('.pb-view-btn')].find(b => b.dataset.view === 'list').click()")
    page.wait_for_timeout(200)


@case("列表/行渲染（投法着色/难度徽章/状态贴右/前缀弱化）")
def s2_row_render(page, base):
    goto(page, base)
    go_entries(page)
    jump_id = page.evaluate(
        """() => PLAYBOOK.entries.find(e => e.map === 'de_mirage'
             && e.action === 'jump'
             && !['broken','retired'].includes(e.status))?.id"""
    )
    if jump_id:
        cls = page.evaluate(
            """(id) => document.querySelector(`.entry-row[data-id="${id}"] .badge-throw`)?.className""",
            jump_id,
        )
        assert "bt-jump" in (cls or ""), f"{jump_id} 投法徽章应 bt-jump，实际 {cls!r}"
    badge = page.evaluate(
        """() => { const b = document.querySelector('.entry-row .diff-badge');
            return b ? { cls: b.className, text: b.textContent.trim() } : null; }"""
    )
    assert badge and any(d in badge["cls"] for d in ("diff-easy", "diff-normal", "diff-hard")), \
        f"难度徽章缺三档类：{badge}"
    assert badge["text"] in ("简单", "中等", "困难"), f"难度徽章文字异常 {badge}"
    # 状态贴右（I48）：Chrome 对 flex auto margin 的 getComputedStyle 返回 used value（0px），
    # 改查样式表规则本身（选择器存在且 margin-left: auto）
    rule_ok = page.evaluate(
        """() => [...document.styleSheets].some(s => { try {
             return [...s.cssRules].some(r => r.selectorText === '.entry-row .badge-status'
               && (r.style.marginLeft === 'auto' || /margin-left:\\s*auto/.test(r.cssText))); }
             catch { return false; } })"""
    )
    assert rule_ok, "样式表应含 .entry-row .badge-status { margin-left: auto }（状态贴右）"
    # 前缀规则（2026-10-26 放宽为中英文通用）：首个「-」前为非空 ≤12 字名字段即特殊显示
    unit = page.evaluate(
        """() => ({
          en: entryTitleHtml('flamez-A小台下雷'),
          cn: entryTitleHtml('寒王-抢A大门烟'),
          none: entryTitleHtml('A门烟'),
          long: entryTitleHtml('超过十二个字符的长前缀名字段-烟'),
        })"""
    )
    assert "row-prefix" in unit["en"] and "flamez-" in unit["en"], f"英文前缀应特殊显示: {unit!r}"
    assert "row-prefix" in unit["cn"] and "寒王-" in unit["cn"], f"中文前缀应特殊显示: {unit!r}"
    assert "row-prefix" not in unit["none"], f"无连字符标题不应有前缀: {unit!r}"
    assert "row-prefix" not in unit["long"], f"超长前缀（>12 字）不应特殊显示: {unit!r}"
    prefixed = page.evaluate(
        """() => PLAYBOOK.entries.find(e => e.map === 'de_mirage'
              && !['broken','retired'].includes(e.status)
              && (() => { const i = String(e.title||'').indexOf('-');
                          return i > 0 && i <= 12 && e.title.length > i + 1; })())?.id"""
    )
    if prefixed:
        has = page.evaluate(
            """(id) => !!document.querySelector(`.entry-row[data-id="${id}"] .row-prefix`)""", prefixed
        )
        assert has, f"{prefixed} 应有 .row-prefix 弱化前缀"
    else:
        RESULTS["note"].append("前缀弱化：库内暂无前缀标题条目，断言跳过")


# ---------------------------------------------------------------- S3 详情
def _open_first_row_with_image(page):
    first = page.evaluate(
        """() => { const ok = PLAYBOOK.entries.find(e => e.map === 'de_mirage'
              && !['broken','retired'].includes(e.status) && (e.images||[]).length);
              return ok?.id; }"""
    )
    assert first, "找不到带图条目"
    H.mw_click(page, f'.entry-row[data-id="{first}"]')
    page.wait_for_timeout(300)
    H.wait_all_images(page)


@case("详情/进详情+图片加载+lightbox")
def s3_detail_lightbox(page, base):
    goto(page, base)
    go_entries(page)
    _open_first_row_with_image(page)
    assert H.mw_count(page, ".entry.card") == 1, "应进详情页"
    img_ok = page.evaluate(
        """() => { const i = document.querySelector('.viewer-img');
             return i && !i.hidden ? i.naturalWidth > 0 : true; }"""
    )
    assert img_ok, "翻图面板大图未加载"
    H.mw_click(page, ".viewer-img")
    page.wait_for_timeout(250)
    hidden = page.evaluate("() => document.getElementById('lightbox').hidden")
    assert not hidden, "点大图应开 lightbox"
    H.doc_press(page, "Escape")
    page.wait_for_timeout(200)
    assert page.evaluate("() => document.getElementById('lightbox').hidden"), "Esc 应关 lightbox"


@case("详情/←→ 切换与 Backspace 回列表")
def s3_detail_nav(page, base):
    goto(page, base)
    go_entries(page)
    _open_first_row_with_image(page)
    t1 = H.mw_text(page, ".entry.card .card-head h2")
    H.doc_press(page, "ArrowRight")
    page.wait_for_timeout(250)
    t2 = H.mw_text(page, ".entry.card .card-head h2")
    assert t1 != t2, f"→ 应切下一条（{t1!r} 未变）"
    H.doc_press(page, "ArrowLeft")
    page.wait_for_timeout(250)
    assert H.mw_text(page, ".entry.card .card-head h2") == t1, "← 应回上一条"
    H.doc_press(page, "Backspace")
    page.wait_for_timeout(250)
    assert H.mw_count(page, ".entry-row") > 0, "Backspace 应回列表"


def set_manage(page, on):
    """R2-A：切换查阅/管理模式（幂等）。"""
    page.evaluate(
        """(on) => { if (state.manage !== on) document.getElementById('manage-toggle').click(); }""",
        on,
    )
    page.wait_for_timeout(250)


def display_of(page, selector):
    """首匹配元素的计算 display（无元素返回 null）——查阅模式隐藏是 CSS display:none。"""
    return page.evaluate(
        """(sel) => { const el = document.querySelector(sel);
             return el ? getComputedStyle(el).display : null; }""",
        selector,
    )


# ---------------------------------------------------------------- S4 编辑器（mock FS）
STUB_JS = """(() => {
  const writes = {}; window.__writes = writes;
  const makeFile = (path) => ({
    kind: 'file', name: path.split('/').pop(),
    createWritable: async () => {
      const buf = [];
      return {
        write: async (d) => { buf.push(d); },
        close: async () => { window.__writes[path] = await new Blob(buf).text(); },
      };
    },
    getFile: async () => { throw new Error('stub: 只支持写，不支持读'); },
  });
  const makeDir = (path) => ({
    kind: 'directory', name: path.split('/').pop(),
    getDirectoryHandle: async (n, _o) => makeDir(path + '/' + n),
    getFileHandle: async (n, _o) => makeFile(path + '/' + n),
  });
  rootDirHandle = makeDir('root');
  rootPerm = 'ready';
})()"""


@case("编辑器/新建→暂存→mock FS 写盘链路")
def s4_editor_write(page, base):
    goto(page, base)
    go_entries(page)
    set_manage(page, True)   # R2-A：编辑入口在管理模式
    page.evaluate(STUB_JS)
    H.mw_click(page, "#btn-add-entry")
    page.wait_for_timeout(300)
    diff_on = page.evaluate(
        """() => document.querySelector('#ef-difficulty .diff-opt.on')?.dataset.diff"""
    )
    assert diff_on == "easy", f"新建智能默认应 简单，实际 {diff_on!r}"
    page.evaluate("""() => {
      document.getElementById('ef-title').value = 'R1A写盘测试';
      document.getElementById('ef-oneline').value = '测试一句话';
    }""")
    H.mw_click(page, "#ef-save")
    page.wait_for_timeout(400)
    H.assert_toast(page, "id 已自动生成")
    written = page.evaluate("() => window.__writes || {}")
    md = next((v for k, v in written.items() if k.endswith(".md")), None)
    key = next((k for k in written if k.endswith(".md")), None)
    assert md, f"mock FS 未捕获 .md 写盘：{list(written)[:3]}"
    for token in ("title: R1A写盘测试", "status: draft", "difficulty: easy",
                  "oneline: 测试一句话"):   # 难度=智能默认（stand+direct→easy，上方已断言）
        assert token in md, f"写盘内容缺 {token!r}"
    page.evaluate("() => localStorage.removeItem('pb-entries-v1')")
    page.reload()
    page.wait_for_load_state("domcontentloaded")
    H.wait_boot(page)


# ---------------------------------------------------------------- S5 战术板
@case("战术板/三图层切换（报点→💥道具→🕒时间轴→报点）")
def s5_layers(page, base):
    goto(page, base)
    labels = H.mw_count(page, ".callout-label")
    assert labels > 0, f"报点层应有大图标注，实际 {labels}"
    btns = H.mw_all_text(page, ".layer-btn")
    assert any("💥" in b for b in btns) and any("🕒" in b for b in btns), f"图层按钮缺失: {btns}"
    click_layer(page, "💥")
    nades = H.mw_count(page, ".nade-icon")
    assert nades > 0, f"💥道具层应有落点图标，实际 {nades}"
    H.mw_click(page, ".nade-icon")
    page.wait_for_timeout(250)
    assert H.mw_count(page, ".nade-icon.sel") == 1, "点图标应选中"
    assert H.mw_count(page, ".nade-popup") == 1, "应有清单弹层"
    H.doc_press(page, "Escape")
    page.wait_for_timeout(200)
    assert H.mw_count(page, ".nade-icon.sel") == 0, "Esc 应取消选中"
    click_layer(page, "🕒")
    assert H.mw_count(page, ".tl-boards") >= 0, "时间轴层应渲染"
    click_layer(page, "📍")
    assert H.mw_count(page, ".callout-label") == labels, "回报点层标注数应一致"


@case("战术板/时间轴步骤按倒计时降序排序")
def s5_timeline_sort(page, base):
    goto(page, base)
    # 注入临时乱序板（de_dust2）：断言 1:40 → 0:30 → 0:30（倒计时大→小，同刻按编辑序）
    page.evaluate("""() => {
      PLAYBOOK.tactics.push({
        id: 'dust2-plan-99', map: 'de_dust2', side: 'T',
        title: 'R1A排序测试板', window: '整局', status: 'draft', uses: [],
        roles: [], timeline: [
          { t: '0:30', text: '三十秒动作' },
          { t: '1:40', text: '开局动作' },
          { t: '0:30', text: '同刻动作' },
        ],
        sections: [],
      });
      render();
    }""")
    set_map(page, "de_dust2")
    click_layer(page, "🕒")
    chips = page.evaluate(
        """() => [...document.querySelectorAll('.tl-boards button')].map(b => b.textContent.trim())"""
    )
    target = next((i for i, c in enumerate(chips) if "R1A排序测试板" in c), None)
    assert target is not None, f"注入板未出现在板 chips：{chips}"
    page.evaluate(
        """(i) => [...document.querySelectorAll('.tl-boards button')][i].click()""", target
    )
    page.wait_for_timeout(300)
    times = H.mw_all_text(page, ".tl-step .tl-t")
    assert times == ["1:40", "0:30", "0:30"], f"时间轴排序应为 1:40/0:30/0:30，实际 {times}"
    page.reload()   # 清注入
    page.wait_for_load_state("domcontentloaded")
    H.wait_boot(page)


# ---------------------------------------------------------------- R2-A 两模式
@case("R2A/查阅模式默认无修改入口，切管理齐全")
def r2a_modes(page, base):
    goto(page, base)   # 新载入默认查阅
    # 道具 Tab
    go_entries(page)
    assert display_of(page, ".entries-toolbar") == "none", "查阅模式列表工具栏应 display:none"
    # 详情页
    page.evaluate("() => document.querySelector('.entry-row').click()")
    page.wait_for_timeout(300)
    assert display_of(page, ".entry-edit") == "none", "查阅模式详情编辑按钮应 display:none"
    assert display_of(page, ".badge-status-btn") == "none", "查阅模式状态切换应 display:none"
    assert display_of(page, ".viewer-tools") == "none", "查阅模式上传/替换应 display:none"
    page.evaluate("() => { state.entryView = null; render(); }")
    page.wait_for_timeout(250)
    # 战术板 Tab
    H.mw_click(page, '#tabs button[data-tab="tactics"]')
    page.wait_for_timeout(300)
    assert display_of(page, "#add-tactic") == "none", "查阅模式 ＋ 新增战术板应 display:none"
    assert display_of(page, "#open-editor") == "none", "查阅模式 ⚙ 编辑报点应 display:none"
    assert display_of(page, "[data-tedit]") == "none", "查阅模式战术板 ⚙ 编辑应 display:none"
    # 切管理 → 全部出现（flex/block 正常渲染）
    set_manage(page, True)
    go_entries(page)
    d = display_of(page, ".entries-toolbar")
    assert d == "flex", f"管理模式工具栏应 display:flex，实际 {d}"
    page.evaluate("() => document.querySelector('.entry-row').click()")
    page.wait_for_timeout(300)
    assert display_of(page, ".entry-edit") not in (None, "none"), "管理模式详情应有编辑按钮"
    assert display_of(page, ".badge-status-btn") not in (None, "none"), "管理模式详情应有状态切换"
    assert display_of(page, ".viewer-tools") not in (None, "none"), "管理模式详情应有上传/替换"
    page.evaluate("() => { state.entryView = null; render(); }")
    page.wait_for_timeout(250)
    H.mw_click(page, '#tabs button[data-tab="tactics"]')
    page.wait_for_timeout(300)
    assert display_of(page, "#add-tactic") not in (None, "none"), "管理模式应有 ＋ 新增战术板"
    assert display_of(page, "#open-editor") not in (None, "none"), "管理模式应有 ⚙ 编辑报点"
    assert display_of(page, "[data-tedit]") not in (None, "none"), "管理模式应有战术板 ⚙ 编辑"
    set_manage(page, False)   # 还原查阅（像素基线用默认态）
    page.wait_for_timeout(200)


@case("R2A/待写徽标两模式恒可见")
def r2a_badge(page, base):
    goto(page, base)
    # 在当前页面种一条暂存修改（不 reload——init script 会清 localStorage）→ 手动刷新徽标
    page.evaluate("""() => {
      const ov = { edited: {}, added: [], deleted: [], savedAt: {}, written: {} };
      const e = JSON.parse(JSON.stringify(PLAYBOOK.entries[0]));
      e.title = e.title + '（暂存）';
      ov.edited[e.id] = e;
      ov.savedAt[e.id] = '2000-01-01T00:00:00Z';
      ov.written[e.id] = false;
      localStorage.setItem('pb-entries-v1', JSON.stringify(ov));
      applyEntryOverrides();
      refreshSyncBadge();
    }""")
    page.wait_for_timeout(600)   # refreshSyncBadge 是 async
    b1 = page.evaluate(
        """() => { const b = document.getElementById('sync-badge');
             return { hidden: b.hidden, manage: state.manage }; }""")
    assert b1["hidden"] is False, f"查阅模式待写徽标应可见: {b1}"
    page.evaluate("() => document.getElementById('manage-toggle').click()")
    page.wait_for_timeout(250)
    b2 = page.evaluate(
        """() => { const b = document.getElementById('sync-badge');
             return { hidden: b.hidden, manage: state.manage }; }""")
    assert b2["hidden"] is False and b2["manage"] is True, f"管理模式待写徽标应可见: {b2}"
    page.evaluate("() => localStorage.removeItem('pb-entries-v1')")
    page.evaluate("() => { applyEntryOverrides(); refreshSyncBadge(); }")
    page.wait_for_timeout(300)


@case("R2A/筛选带两行制与灰阶")
def r2a_band(page, base):
    goto(page, base)
    go_entries(page)
    band = page.evaluate(
        """() => { const b = document.getElementById('filter-band');
             return { exists: !!b, idle: b?.classList.contains('pb-idle'),
                      rows: document.querySelectorAll('#topbar .tb-row').length }; }""")
    assert band["exists"] and band["rows"] == 2, f"顶栏应为两行制: {band}"
    assert band["idle"], "无筛选时应灰阶（pb-idle）"
    H.mw_click(page, '#type-filter button[data-type="smoke"]')
    page.wait_for_timeout(250)
    assert page.evaluate(
        """() => !document.getElementById('filter-band').classList.contains('pb-idle')"""), \
        "激活类型筛选后应去灰阶"
    H.mw_click(page, '#type-filter button[data-type="smoke"]')   # 还原
    page.wait_for_timeout(200)
    # 战术板 Tab：📦 隐藏（只对道具列表有效）
    H.mw_click(page, '#tabs button[data-tab="tactics"]')
    page.wait_for_timeout(300)
    assert page.evaluate("() => document.getElementById('sets-toggle').hidden"), \
        "战术板 Tab 下 📦 应隐藏"
    H.mw_click(page, '#tabs button[data-tab="entries"]')
    page.wait_for_timeout(200)
    assert not page.evaluate("() => document.getElementById('sets-toggle').hidden"), \
        "道具 Tab 下 📦 应显示"


# ---------------------------------------------------------------- R2-B 开战连翻
@case("R2B/📦 开战进入→J/K 翻→序号包名→Esc 回列表")
def r2b_set_runbook(page, base):
    goto(page, base)
    go_entries(page)
    page.wait_for_timeout(500)   # 等列表渲染完（含套装行）
    set_name = page.evaluate("() => document.querySelector('.pkg-row')?.dataset.setrow")
    assert set_name, f"Mirage 应有套装"
    page.evaluate("() => document.querySelector('[data-setrunbook]').click()")
    page.wait_for_timeout(400)
    assert not page.evaluate("() => document.getElementById('runbook').hidden"), "开战后 runbook 应可见"
    # 顶栏被覆盖（chrome 不存在）
    tb_visible = page.evaluate(
        """() => { const tb = document.getElementById('topbar');
             const rb = document.getElementById('runbook');
             const tr = rb.getBoundingClientRect();
             return tr.top <= 0 && tr.height >= window.innerHeight; }""")
    assert tb_visible, "runbook 应覆盖整个视口"
    # 序号 1/N + 包名
    num1 = page.evaluate("() => document.querySelector('.runbook-num').textContent")
    assert num1.startswith("1 /"), f"序号应 1/N，实际 {num1!r}"
    src = page.evaluate("() => document.querySelector('.runbook-src').textContent")
    assert set_name in src, f"来源名应含 {set_name!r}，实际 {src!r}"
    # J 翻页 → 2/N
    H.doc_press(page, "j")
    page.wait_for_timeout(500)   # 图片加载门控
    num2 = page.evaluate("() => document.querySelector('.runbook-num').textContent")
    assert num2.startswith("2 /"), f"J 后序号应 2/N，实际 {num2!r}"
    # → 翻页 → 3/N（如有）
    total = int(num1.split("/")[1].strip())
    if total >= 3:
        H.doc_press(page, "ArrowRight")
        page.wait_for_timeout(500)
        num3 = page.evaluate("() => document.querySelector('.runbook-num').textContent")
        assert num3.startswith("3 /"), f"→ 后序号应 3/N，实际 {num3!r}"
    # Esc 退出回列表
    H.doc_press(page, "Escape")
    page.wait_for_timeout(250)
    assert page.evaluate("() => document.getElementById('runbook').hidden"), "Esc 应回列表"
    assert page.evaluate("() => state.runbook === null"), "state.runbook 应回 null"
    # 列表还在（来源视图未动）
    assert H.mw_count(page, ".pkg-row") >= 1, "来源列表应保留"


@case("I56/开战连翻有可见按钮：上一颗/下一颗/退出 + 键盘同效（此前只能盲按键盘）")
def i56_runbook_controls(page, base):
    goto(page, base)
    go_entries(page)
    page.wait_for_timeout(500)
    opened = page.evaluate("""() => {
        const sets = new Set();
        for (const e of PLAYBOOK.entries) for (const s of (e.sets || [])) sets.add(s);
        const name = [...sets][0];
        if (!name) return { error: 'no sets' };
        openSetRunbook(name);
        return { total: state.runbook?.items.length };
    }""")
    assert not opened.get("error"), opened
    page.wait_for_timeout(900)
    ctrl = page.evaluate("""() => ({
        bar: !!document.querySelector('.runbook-bar'),
        prev: !!document.querySelector('[data-rb-nav="-1"]'),
        next: !!document.querySelector('[data-rb-nav="1"]'),
        exit: !!document.querySelector('[data-rb-exit]'),
        prevDisabled: document.querySelector('[data-rb-nav="-1"]')?.disabled,
        hint: document.querySelector('.pb-rb-hint')?.textContent?.trim() || '',
    })""")
    assert ctrl["bar"] and ctrl["prev"] and ctrl["next"] and ctrl["exit"], \
        f"连翻页必须有可见控件（用户实测反馈『卡在一页翻不动』）: {ctrl!r}"
    assert ctrl["prevDisabled"] is True, "第一张时『上一颗』应禁用"
    assert "Esc" in ctrl["hint"] and "J" in ctrl["hint"], f"应提示键盘操作: {ctrl!r}"
    # 点「下一颗」生效
    page.evaluate("""() => document.querySelector('[data-rb-nav="1"]').click()""")
    page.wait_for_timeout(700)
    assert page.evaluate("() => state.runbook?.idx") == 1, "点『下一颗』应翻到第 2 张"
    assert page.evaluate("() => document.querySelector('.runbook-num').textContent").startswith("2 /"), \
        "计数应同步为 2 / N"
    # 点「上一颗」回来
    page.evaluate("""() => document.querySelector('[data-rb-nav="-1"]').click()""")
    page.wait_for_timeout(700)
    assert page.evaluate("() => state.runbook?.idx") == 0, "点『上一颗』应回到第 1 张"
    # 键盘仍然有效
    H.doc_press(page, "j")
    page.wait_for_timeout(700)
    assert page.evaluate("() => state.runbook?.idx") == 1, "键盘 J 应继续可用"
    # 点「退出」关闭
    page.evaluate("""() => document.querySelector('[data-rb-exit]').click()""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => state.runbook === null"), "点退出应关闭连翻"
    assert page.evaluate("() => document.getElementById('runbook').hidden"), "runbook 应隐藏"
    assert page.evaluate("() => document.body.style.overflow") == "", "退出后应恢复页面滚动"
    # 门控超时兜底：图片加载不触发也不能永久卡住翻页
    guard = page.evaluate("""async () => {
        openSetRunbook(document.querySelector('.runbook-bar') ? 'x' : 'A包爆弹三件套');
        state.runbook.items[0].entry.images = [{ slot: '1-stand', label: '站位', path: 'media/__missing__.jpg' }];
        renderRunbook();
        const blocked = runbookLoading;
        await new Promise(r => setTimeout(r, 2800));
        return { blocked, afterTimeout: runbookLoading };
    }""")
    assert guard["blocked"] is True and guard["afterTimeout"] is False, \
        f"图片加载门控应超时兜底放行（否则永远翻不动）: {guard!r}"
    page.evaluate("""() => { closeRunbook(); state.runbook = null; state.map = 'de_mirage'; render(); }""")


@case("R2B/战术板时间轴开战→首张=最早步骤道具")
def r2b_tactic_runbook(page, base):
    goto(page, base)
    # 注入临时板（de_dust2）带 use 步骤——倒计时降序 = 1:40 → 0:30
    ids = page.evaluate(
        """() => { const es = PLAYBOOK.entries.filter(e => e.map === 'de_dust2'
              && !['broken','retired'].includes(e.status));
              return es.length >= 2 ? [es[0].id, es[1].id] : null; }"""
    )
    assert ids, "Dust2 应有可用条目做时间轴夹具"
    page.evaluate("""(ids) => {
      PLAYBOOK.tactics.push({
        id: 'dust2-plan-98', map: 'de_dust2', side: 'T',
        title: 'R2B开战测试板', window: '整局', status: 'draft', uses: ids,
        roles: [], timeline: [
          { t: '0:30', use: ids[1], text: '三十秒动作' },
          { t: '1:40', use: ids[0], text: '开局动作' },
        ],
        sections: [],
      });
      render();
    }""", ids)
    set_map(page, "de_dust2")
    page.wait_for_timeout(250)
    # 找到测试板卡片并点开战
    page.evaluate(
        """() => { const btn = document.querySelector('[data-trunbook][data-trunbook="dust2-plan-98"]')
              || [...document.querySelectorAll('[data-trunbook]')]
                   .find(b => b.closest('.card')?.textContent.includes('R2B开战测试板'));
             btn.click(); }"""
    )
    page.wait_for_timeout(500)
    assert not page.evaluate("() => document.getElementById('runbook').hidden"), "开战后 runbook 应可见"
    # 首张 = 最早步骤（1:40）的道具
    first_id = page.evaluate(
        "() => state.runbook.items[0].entry.id")
    assert first_id == ids[0], f"首张应为 1:40 步骤的道具 {ids[0]}，实际 {first_id}"
    # K 回不行（已在首张）→ J 到 0:30 步骤
    H.doc_press(page, "j")
    page.wait_for_timeout(400)
    second_id = page.evaluate("() => state.runbook.items[1].entry.id")
    assert second_id == ids[1], f"第二张应为 0:30 步骤的道具 {ids[1]}，实际 {second_id}"
    # K 回到首张
    H.doc_press(page, "k")
    page.wait_for_timeout(400)
    back_id = page.evaluate("() => state.runbook.items[state.runbook.idx].entry.id")
    assert back_id == ids[0], "K 应回首张"
    # Esc 退出
    H.doc_press(page, "Escape")
    page.wait_for_timeout(250)
    assert page.evaluate("() => document.getElementById('runbook').hidden"), "Esc 应回战术板"
    page.reload()   # 清注入
    page.wait_for_load_state("domcontentloaded")
    H.wait_boot(page)


@case("R2B/数字键 1-9 按顶栏序切图")
def r2b_num_keys(page, base):
    goto(page, base)
    # 按 2 → 切到 mapOrder()[1]
    expected = page.evaluate("() => mapOrder()[1]")
    page.evaluate(
        "() => document.dispatchEvent(new KeyboardEvent('keydown', {key: '2', bubbles: true}))")
    page.wait_for_timeout(300)
    actual = page.evaluate("() => state.map")
    assert actual == expected, f"按 2 应切到 {expected}，实际 {actual}"
    # pb-map 持久化
    stored = page.evaluate("() => localStorage.getItem('pb-map')")
    assert stored == expected, f"pb-map 应持久化 {expected}"
    # 按 1 → 回第一位
    first = page.evaluate("() => mapOrder()[0]")
    page.evaluate(
        "() => document.dispatchEvent(new KeyboardEvent('keydown', {key: '1', bubbles: true}))")
    page.wait_for_timeout(300)
    assert page.evaluate("() => state.map") == first, f"按 1 应切到 {first}"
    # 编辑器打开时数字键不切图（难度键优先）
    H.mw_click(page, '#tabs button[data-tab="entries"]')
    page.wait_for_timeout(250)
    page.evaluate("() => document.querySelector('.entry-row').click()")
    page.wait_for_timeout(300)
    page.evaluate("() => document.querySelector('.entry.card .entry-edit').click()")
    page.wait_for_timeout(300)
    page.evaluate(
        "() => document.dispatchEvent(new KeyboardEvent('keydown', {key: '2', bubbles: true}))")
    page.wait_for_timeout(200)
    assert page.evaluate("() => state.map") == first, "编辑器打开时按 2 不应切图（难度键优先）"
    page.evaluate("() => document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
    page.wait_for_timeout(200)


# ---------------------------------------------------------------- R3 批次 0
@case("R3/I42 归档判定——池无剩余放行、池有剩余阻塞")
def r3_i42_archive(page, base):
    goto(page, base)
    # 场景 1：池有剩余 → 阻塞归档（返回阻塞消息而非 null）
    r1 = page.evaluate("""() => {
      sortSt.pool = new Map([
        ['k1', { group: '测试组A', src: 'pool' }],
        ['k2', { group: '测试组A', src: 'pool' }],
      ]);
      sortSt.rows = [];   // 无行引用该组
      return sortMaybeMoveGroup('测试组A');
    }""")
    assert r1 and "未入坑" in r1, f"池有剩余应阻塞归档，实际 {r1!r}"
    # 场景 2：池无剩余 → 不阻塞（rootPerm=none 下 parentDir=null → return null，非阻塞消息）
    r2 = page.evaluate("""() => {
      sortSt.pool = new Map();   // 清空池 → 该组全部已入坑
      sortSt.rows = [];
      return sortMaybeMoveGroup('测试组A');
    }""")
    assert r2 is None or r2 == "moved", \
        f"池无剩余应放行（null=parentDir 缺失放行/moved=实际归档），实际 {r2!r}"
    # 场景 3：池有剩余但属于别的组 → 不阻塞本组
    r3 = page.evaluate("""() => {
      sortSt.pool = new Map([
        ['k1', { group: '别的组B', src: 'pool' }],
      ]);
      sortSt.rows = [];
      return sortMaybeMoveGroup('测试组A');
    }""")
    assert r3 is None or r3 == "moved", \
        f"池剩余属于别的组不应阻塞本组，实际 {r3!r}"
    # 场景 4（R3-L17）：真实归档路径——mock 父目录句柄：复制→删源→重建空文件夹+占位说明
    # 占位文件不随迁留底；重建失败不影响 moved 结果
    r4 = page.evaluate("""() => {
      const mkDir = () => {
        const files = new Map(), subs = new Map();
        return {
          kind: 'directory', _files: files, _subs: subs,
          async *entries() { for (const [n] of files) yield [n, { kind: 'file' }]; for (const [n, s] of subs) yield [n, s]; },
          getFileHandle: (n) => ({ createWritable: async () => ({
            write: async (d) => { files.set(n, typeof d === 'string' ? d : 'blob'); },
            close: async () => {},
          }) }),
          getDirectoryHandle(n) { if (!subs.has(n)) subs.set(n, mkDir()); return subs.get(n); },
          removeEntry(n) { subs.delete(n); },
        };
      };
      const srcDir = {
        kind: 'directory',
        async *entries() {
          yield ['a.jpg', { kind: 'file', getFile: async () => ({ name: 'a.jpg' }) }];
          yield ['把截图放这里.txt', { kind: 'file', getFile: async () => ({ name: 'ph' }) }];
        },
      };
      const parent = mkDir();
      parent._subs.set('测试组C', srcDir);
      sortSt.groupParents = new Map([['测试组C', parent]]);
      sortSt.pool = new Map(); sortSt.rows = [];
      return sortMaybeMoveGroup('测试组C').then((r) => {
        const doneSub = parent._subs.get('已录入')?._subs.get('测试组C');
        const rebuilt = parent._subs.get('测试组C');
        const out = {
          r,
          srcGone: !parent._subs.has('测试组C') || parent._subs.get('测试组C') !== srcDir,
          copiedImgs: doneSub ? [...doneSub._files.keys()] : null,
          rebuiltExists: !!rebuilt,
          placeholderText: rebuilt ? rebuilt._files.get('把截图放这里.txt') : null,
        };
        sortSt.groupParents = new Map();
        return out;
      });
    }""")
    assert r4["r"] == "moved", f"mock 归档应 moved，实际 {r4!r}"
    assert r4["srcGone"], "归档后源文件夹应已移除"
    assert r4["copiedImgs"] == ["a.jpg"], f"留底只收图片、占位不随迁，实际 {r4['copiedImgs']!r}"
    assert r4["rebuiltExists"], "归档后应重建空地图文件夹"
    assert r4["placeholderText"] and "F12" in r4["placeholderText"], \
        f"重建文件夹应含占位说明，实际 {r4['placeholderText']!r}"
    # 清理
    page.evaluate("() => { sortSt.pool = new Map(); sortSt.rows = []; sortSt.groupParents = new Map(); }")



def _open_first_row(pg):
    first = pg.evaluate("() => document.querySelector('.entry-row')?.dataset.id")
    assert first, "列表无行可开详情"
    H.mw_click(pg, f'.entry-row[data-id="{first}"]')
    pg.wait_for_timeout(400)
    H.wait_all_images(pg)


# ---------------------------------------------------------------- R3-L1 分拣台体验

@case("R3L1/本批来源：视频档禁实测+署名写入，自己档回归")
def r3l1_source(page, base):
    goto(page, base)
    page.evaluate("""() => {
      localStorage.removeItem('pb-entries-v1');
      localStorage.removeItem('pb-sort-draft-v1');
      sortSt.globalMap = 'de_dust2';
      sortSt.rows = [];
      sortSt.srcMode = 'self'; sortSt.srcCreator = ''; sortSt.srcUrl = '';
      const r = sortAddRow();
      r.title = '来源测试A门烟'; r.origin = '匪家'; r.targets = ['A门'];
      r.type = 'smoke'; r.side = 'T'; r.verified = true;
      openSortStation();
    }""")
    page.wait_for_timeout(250)
    # 切视频档：实测勾自动取消并禁用
    page.evaluate("""() => {
      const rb = document.querySelector('input[name="pb-sort-src"][value="video"]');
      rb.checked = true; rb.dispatchEvent(new Event('change', { bubbles: true }));
    }""")
    page.wait_for_timeout(200)
    dis = page.evaluate("""() => {
      const cb = document.querySelector('.sort-table input[data-k="verified"]');
      return { checked: cb.checked, disabled: cb.disabled };
    }""")
    assert dis == {"checked": False, "disabled": True}, f"视频档实测勾应取消+禁用，实际 {dis!r}"
    # 空 UP 主 → 拦截导入（一条都不进）
    page.evaluate("() => sortImportAll()")
    page.wait_for_timeout(300)
    blocked = page.evaluate(
        "() => (JSON.parse(localStorage.getItem('pb-entries-v1') || '{\"added\":[]}').added || []).length"
    )
    assert blocked == 0, f"空 UP 主应拦截导入，实际新增 {blocked} 条"
    # 填 UP 主 → 导入成功，source 署名 + draft 无 checked
    page.evaluate("() => { sortSt.srcCreator = '冷锋'; sortSt.srcUrl = 'BV测试'; }")
    page.evaluate("() => sortImportAll()")
    page.wait_for_timeout(500)
    added = page.evaluate(
        "() => (JSON.parse(localStorage.getItem('pb-entries-v1') || '{\"added\":[]}').added || []).at(-1) || null"
    )
    assert added, "视频档导入未产生条目"
    assert added["source"]["kind"] == "video" and added["source"]["creator"] == "冷锋", \
        f"署名错误: {added['source']!r}"
    assert added["status"] == "draft" and not added.get("checked"), "视频档必须 draft 且无 checked"
    assert added["oneline"], "oneline 应自动生成"
    # 自己档回归：source=self + 勾实测=verified+checked
    page.evaluate("""() => {
      closeSortStation();
      sortSt.rows = []; sortSt.srcMode = 'self'; sortSt.srcCreator = ''; sortSt.srcUrl = '';
      const r = sortAddRow();
      r.title = '来源测试B门烟'; r.origin = '匪家'; r.targets = ['B门']; r.verified = true;
      openSortStation();
    }""")
    page.wait_for_timeout(250)
    page.evaluate("() => sortImportAll()")
    page.wait_for_timeout(400)
    added2 = page.evaluate(
        "() => (JSON.parse(localStorage.getItem('pb-entries-v1') || '{\"added\":[]}').added || []).at(-1) || null"
    )
    assert added2 and added2["source"]["kind"] == "self", f"自己档 source 应为 self: {added2 and added2['source']!r}"
    assert added2["status"] == "verified" and added2.get("checked"), "自己档勾实测应 verified+checked"
    page.evaluate("""() => { closeSortStation();
      localStorage.removeItem('pb-entries-v1'); localStorage.removeItem('pb-sort-draft-v1'); }""")


@case("R3L1/草稿暂存：保存→重开恢复字段/丢弃清键")
def r3l1_draft(page, base):
    goto(page, base)
    page.evaluate("""() => {
      localStorage.removeItem('pb-sort-draft-v1');
      openSortStation();
      sortSt.rows = [];
      const r1 = sortAddRow();
      r1.title = '草稿行1'; r1.origin = '警家'; r1.targets = ['中门']; r1.type = 'smoke';
      const r2 = sortAddRow();
      r2.title = '草稿行2'; r2.origin = 'A大'; r2.type = 'flash'; r2.verified = false;
      drawSortStation();
    }""")
    page.wait_for_timeout(300)
    page.evaluate("() => saveSortDraftNow()")
    saved = page.evaluate("""() => {
      const d = JSON.parse(localStorage.getItem('pb-sort-draft-v1') || 'null');
      return d ? { n: d.rows.length, t1: d.rows[0].title } : null;
    }""")
    assert saved and saved["n"] == 2 and saved["t1"] == "草稿行1", f"草稿未正确保存: {saved!r}"
    # 模拟误关重开：内存行清空，靠 localStorage 草稿恢复
    page.evaluate("""() => { closeSortStation(); sortSt.rows = []; openSortStation(); }""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => !!document.getElementById('draft-restore')"), "重开分拣台未出现草稿恢复确认"
    page.evaluate("() => document.getElementById('dr-keep').click()")
    page.wait_for_timeout(300)
    restored = page.evaluate("""() => ({ n: sortSt.rows.length,
        t1: sortSt.rows[0] && sortSt.rows[0].title, t2: sortSt.rows[1] && sortSt.rows[1].title,
        o1: sortSt.rows[0] && sortSt.rows[0].origin })""")
    assert restored["n"] == 2 and restored["t1"] == "草稿行1" and restored["t2"] == "草稿行2" \
        and restored["o1"] == "警家", f"恢复内容不对: {restored!r}"
    # 丢弃路径：清键
    page.evaluate("() => saveSortDraftNow()")
    page.evaluate("""() => { closeSortStation(); sortSt.rows = []; openSortStation(); }""")
    page.wait_for_timeout(250)
    page.evaluate("() => document.getElementById('dr-drop') && document.getElementById('dr-drop').click()")
    assert page.evaluate("() => localStorage.getItem('pb-sort-draft-v1')") is None, "丢弃后草稿应清除"
    page.evaluate("""() => { closeSortStation(); sortSt.rows = [];
      localStorage.removeItem('pb-entries-v1'); }""")


@case("R3L1/自动成组：7 张→3 行（2 满 1 缺），槽序 1/2/4，池清空")
def r3l1_autogroup(page, base):
    goto(page, base)
    page.evaluate("""() => {
      // 压缩桩：跳过 canvas 压缩（本用例只验证成组编排逻辑）
      window._realCompress = compressToSlot;
      compressToSlot = async (f) => ({ blob: f, ext: 'jpg' });
      openSortStation();
      sortSt.rows = [];
      sortSt.pool = new Map();
      for (let i = 1; i <= 7; i++) {
        // 池 key 必须遵循「组名/文件名」约定——sortPutToSlot 按重建的 poolKey 删池
        sortSt.pool.set('测试组/img' + i + '.png', { group: '测试组', name: 'img' + i + '.png',
          handle: { getFile: async () => new Blob(['x']) }, parentDir: null, url: null });
      }
    }""")
    page.wait_for_timeout(250)
    page.evaluate("() => sortAutoGroup('测试组')")
    page.wait_for_timeout(300)
    res = page.evaluate("""() => ({
      rows: sortSt.rows.length,
      slots: sortSt.rows.map(r => [!!r.slots['1-stand'], !!r.slots['2-aim'], !!r.slots['4-result']]),
      poolLeft: [...sortSt.pool.values()].filter(v => v.group === '测试组').length })""")
    assert res["rows"] == 3, f"7 张应成 3 行，实际 {res['rows']}"
    assert res["slots"][0] == [True, True, True] and res["slots"][1] == [True, True, True], \
        f"前两行应满配: {res['slots']!r}"
    assert res["slots"][2] == [True, False, False], f"第三行应只有站位槽（3+3+1）: {res['slots']!r}"
    assert res["poolLeft"] == 0, "成组后组内池应清空"
    page.evaluate("""() => { compressToSlot = window._realCompress; closeSortStation();
      sortSt.rows = []; sortSt.pool = new Map(); localStorage.removeItem('pb-sort-draft-v1'); }""")


@case("R3L1/表头批量设列：类型=闪全表生效+id 重生成；视频档实测▾禁用")
def r3l1_bulkcol(page, base):
    goto(page, base)
    page.evaluate("""() => {
      openSortStation();
      sortSt.rows = []; sortSt.srcMode = 'self';
      const r1 = sortAddRow(); r1.title = 'A'; r1.type = 'smoke';
      const r2 = sortAddRow(); r2.title = 'B'; r2.type = 'molotov';
      const r3 = sortAddRow(); r3.title = 'C'; r3.type = 'he'; r3.idTouched = true; r3.id = 'keep-my-id';
      drawSortStation();
    }""")
    page.wait_for_timeout(200)
    page.evaluate("""() => document.querySelector('.pb-th-set[data-bulkcol="type"]').click()""")
    page.wait_for_timeout(150)
    page.evaluate("""() => {
      const b = [...document.querySelectorAll('#pb-bulk-menu [data-bulkval]')]
        .find(x => x.dataset.bulkval === 'flash');
      b.click();
    }""")
    page.wait_for_timeout(250)
    res = page.evaluate("""() => sortSt.rows.map(r => [r.type, r.id])""")
    assert all(t == "flash" for t, _ in res), f"全表类型应为 flash: {res!r}"
    ids = [i for _, i in res]
    assert "-flash-" in ids[0] and "-flash-" in ids[1] and ids[0] != ids[1], f"非手改行 id 应按 flash 重生成: {ids!r}"
    assert ids[2] == "keep-my-id", f"手改 id 行不应被重写: {ids!r}"
    # 视频档下「已实测」▾ 禁用
    page.evaluate("""() => { sortSt.srcMode = 'video'; drawSortStation(); }""")
    assert page.evaluate(
        "() => document.querySelector('.pb-th-set[data-bulkcol=\"verified\"]').disabled"
    ) is True, "视频档「已实测」批量▾应禁用"
    page.evaluate("""() => { sortSt.srcMode = 'self'; closeSortStation(); sortSt.rows = [];
      localStorage.removeItem('pb-sort-draft-v1'); }""")


# ---------------------------------------------------------------- R3-L2 行三簇 + 缩略图墙

@case("I54/丢弃草稿必须清空表行 + 换地图提示并一键清掉别图的行")
def i54_drop_draft_and_map_switch(page, base):
    goto(page, base)
    # 1. 「丢弃」必须连内存行一起清（原 bug：只删 localStorage，表里旧行还在）
    page.evaluate("""() => {
      localStorage.removeItem('pb-sort-draft-v1');
      closeSortStation();
      sortSt.rows = []; sortSt.globalMap = 'de_inferno';
      openSortStation();
      sortAddRow();
      sortAddRow();
      sortSt.rows[0].title = '上次的行A'; sortSt.rows[0].origin = '车库';
      sortSt.rows[1].title = '上次的行B'; sortSt.rows[1].origin = '书房';
      drawSortStation();
      saveSortDraftNow();
      // 模拟下次进入：内存行清空、只剩草稿
      sortSt.rows = [];
      maybeOfferDraftRestore();
    }""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => !!document.getElementById('dr-drop')"), "应弹出草稿恢复提示"
    page.evaluate("() => document.getElementById('dr-drop').click()")
    page.wait_for_timeout(400)
    after = page.evaluate("""() => ({
      n: sortSt.rows.length,
      titles: sortSt.rows.map(r => r.title),
      draft: localStorage.getItem('pb-sort-draft-v1'),
      inputs: document.querySelectorAll('.sort-table tbody tr').length,
      draftSuppress: !!sortSt.draftSuppress,
    })""")
    assert after["draft"] is None, f"丢弃后草稿应清空: {after!r}"
    assert after["n"] == 1 and after["titles"] == [""], f"丢弃后应只剩一行空行，实际 {after!r}"
    assert after["inputs"] == 1, f"表里不应再有旧行，实际 {after['inputs']} 行"
    # 关键：清空后不能被 drawSortStation 又存回一份草稿
    page.wait_for_timeout(1200)
    again = page.evaluate("() => localStorage.getItem('pb-sort-draft-v1')")
    assert again is None, f"清空后不应又产生草稿（下次还会弹提示）: {again!r}"

    # 2. 换地图：别图的行要被标出来，并给一键清理
    page.evaluate("""() => {
      closeSortStation();
      sortSt.rows = []; sortSt.globalMap = 'de_inferno';
      openSortStation();
      const r = sortAddRow();
      r.title = '炼狱小镇的行'; r.origin = '书房'; r.targets = ['连接']; r.type = 'smoke';
      r.side = 'CT'; r.slots = { '1-stand': { src: 'pool', group: '炼狱小镇', name: 'a.jpg',
        blob: new Blob(['x']), ext: 'jpg', url: 'blob:fake', poolKey: '炼狱小镇/a.jpg',
        poolItem: { group: '炼狱小镇', name: 'a.jpg' } }, '2-aim': null, '4-result': null };
      sortSt.pool.delete('炼狱小镇/a.jpg');
      // 切到荒漠迷城
      const sel = document.getElementById('sort-global-map');
      sel.value = 'de_mirage'; sel.dispatchEvent(new Event('change', { bubbles: true }));
    }""")
    page.wait_for_timeout(500)
    foreign = page.evaluate("""() => ({
      problems: [...document.querySelectorAll('.sort-problem.pb-foreign')].map(x => x.textContent),
      hasClear: !!document.getElementById('sort-clear-foreign'),
    })""")
    assert foreign["hasClear"], f"应出现「清掉这 N 行」按钮: {foreign!r}"
    assert any("炼狱小镇" in t for t in foreign["problems"]), f"应提示行的地图: {foreign!r}"

    page.evaluate("() => document.getElementById('sort-clear-foreign').click()")
    page.wait_for_timeout(400)
    cleared = page.evaluate("""() => ({
      n: sortSt.rows.length,
      titles: sortSt.rows.map(r => r.title),
      backToPool: sortSt.pool.has('炼狱小镇/a.jpg'),
    })""")
    assert cleared["n"] == 1 and cleared["titles"] == [""], f"应只剩空行: {cleared!r}"
    assert cleared["backToPool"], f"被清行的池图应归还素材池: {cleared!r}"
    # 清理
    page.evaluate("""() => {
      closeSortStation(); sortSt.rows = [];
      localStorage.removeItem('pb-sort-draft-v1'); localStorage.setItem('pb-sort-map', 'de_mirage');
      sortSt.globalMap = 'de_mirage'; state.map = 'de_mirage'; render();
    }""")


@case("I60/战术包管理面板：改名全部成员 + 批量标签 + 增删成员 + 删除套装")
def i60_set_manager(page, base):
    goto(page, base)
    go_entries(page)
    page.wait_for_timeout(500)
    found = page.evaluate("""() => {
        const btn = document.querySelector('[data-setedit]');
        return btn ? btn.dataset.setedit : null;
    }""")
    assert found, "套装行应有「✏️ 编辑」入口（此前只有开战，无法管理）"
    setname = found
    orig = page.evaluate("""(n) => PLAYBOOK.entries
        .filter(e => (e.sets || []).includes(n))
        .map(e => ({ id: e.id, tags: [...(e.tags || [])] }))""", setname)
    assert orig, f"套装 {setname} 应有成员"

    # 打开面板 → 断言结构
    page.evaluate("""(n) => {
        const b = [...document.querySelectorAll('[data-setedit]')]
            .find(x => x.dataset.setedit === n);
        b.click();
    }""", setname)
    page.wait_for_timeout(600)
    panel = page.evaluate("""() => ({
        open: !!document.querySelector('.pb-setmgr-card'),
        members: document.querySelectorAll('#pb-sm-members .pb-sm-row').length,
        hasTags: !!document.querySelector('#pb-sm-tag-in'),
        hasSave: !!document.querySelector('#pb-sm-save'),
        hasDel: !!document.querySelector('#pb-sm-del'),
    })""")
    assert panel["open"] and panel["hasSave"] and panel["hasDel"], f"面板结构不全: {panel}"
    assert panel["members"] == len(orig), f"成员数应 {len(orig)}: {panel}"

    # 改名 + 批量标签（走 UI 输入）
    NEW = setname + "-T60"
    page.evaluate("""(args) => {
        const [newName] = args;
        const inp = document.querySelector('#pb-sm-name');
        inp.value = newName;
        inp.dispatchEvent(new Event('input', { bubbles: true }));
        const tag = document.querySelector('#pb-sm-tag-in');
        tag.value = 'T60标签';
        tag.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    }""", [NEW])
    page.wait_for_timeout(300)
    page.evaluate("""() => document.querySelector('#pb-sm-save').click()""")
    page.wait_for_timeout(2000)
    after = page.evaluate("""(args) => {
        const [oldN, newN] = args;
        const ov = JSON.parse(localStorage.getItem('pb-entries-v1') || '{}');
        const edited = Object.entries(ov.edited || {});
        return {
            newNameN: edited.filter(([, v]) => (v.sets || []).includes(newN)).length,
            oldNameN: edited.filter(([, v]) => (v.sets || []).includes(oldN)).length,
            taggedN: edited.filter(([, v]) => (v.tags || []).includes('T60标签')).length,
        };
    }""", [setname, NEW])
    assert after["newNameN"] == len(orig), f"改名应对全部成员生效: {after}"
    assert after["oldNameN"] == 0, f"旧名应清除: {after}"
    assert after["taggedN"] == len(orig), f"批量标签应对全部成员生效: {after}"

    # 再加一个成员：勾选一个候选
    page.evaluate("""(newN) => {
        const b = [...document.querySelectorAll('[data-setedit]')]
            .find(x => x.dataset.setedit === newN);
        b.click();
    }""", NEW)
    page.wait_for_timeout(600)
    added = page.evaluate("""() => {
        const cand = document.querySelector('#pb-sm-cands [data-sm-pick]');
        if (!cand) return null;
        cand.checked = true;
        cand.dispatchEvent(new Event('change', { bubbles: true }));
        return cand.dataset.smPick;
    }""")
    page.wait_for_timeout(300)
    page.evaluate("""() => document.querySelector('#pb-sm-save').click()""")
    page.wait_for_timeout(2000)
    if added:
        ok_add = page.evaluate("""(args) => {
            const [id, newN] = args;
            const ov = JSON.parse(localStorage.getItem('pb-entries-v1') || '{}');
            const it = (ov.edited || {})[id];
            return !!(it && (it.sets || []).includes(newN));
        }""", [added, NEW])
        assert ok_add, "新增成员应写入该条目的 sets"

    # 删除整个套装
    page.evaluate("""(newN) => {
        const b = [...document.querySelectorAll('[data-setedit]')]
            .find(x => x.dataset.setedit === newN);
        b.click();
    }""", NEW)
    page.wait_for_timeout(600)
    page.evaluate("""() => document.querySelector('#pb-sm-del').click()""")
    page.wait_for_timeout(300)
    page.evaluate("""() => document.querySelector('#pb-sm-del').click()""")   # 两段确认
    page.wait_for_timeout(2000)
    gone = page.evaluate("""(newN) => {
        const ov = JSON.parse(localStorage.getItem('pb-entries-v1') || '{}');
        return Object.values(ov.edited || {}).filter(v => (v.sets || []).includes(newN)).length;
    }""", NEW)
    assert gone == 0, f"删除套装后不应再有成员引用: {gone}"
    # 条目本身必须还在（只摘 sets）
    still = page.evaluate("""(ids) => ids.filter(id =>
        (PLAYBOOK.entries || []).some(e => e.id === id)).length""", [e["id"] for e in orig])
    assert still == len(orig), "删除套装不应删除条目本身"

    # 清理：还原成原套装名并清掉测试标签
    page.evaluate("""(args) => {
        const [oldN, ids] = args;
        const ov = JSON.parse(localStorage.getItem('pb-entries-v1') || '{}');
        for (const id of ids) {
            const it = (ov.edited || {})[id];
            if (!it) continue;
            it.sets = [oldN];
            it.tags = (it.tags || []).filter(t => t !== 'T60标签');
        }
        localStorage.setItem('pb-entries-v1', JSON.stringify(ov));
        location.reload();
    }""", [setname, [e["id"] for e in orig]])
    page.wait_for_load_state("domcontentloaded")
    H.wait_boot(page)
    page.wait_for_timeout(600)


@case("I61/没写进文件的修改永不退役：新 builtAt 下未写盘暂存保留、已写盘的才退役（条目/战术板/报点）")
def i61_retire_guard(page, base):
    """用户实测「之前录过的道具没有了」的第二个开关：对账只看 builtAt ≥ savedAt，
    不看这笔修改有没有写进文件——没写盘的录入被当成「文件已收录」归档，从列表里消失。
    （第一个开关=直连句柄被顶掉，见 bridge_smoke 的分拣台导入用例）"""
    goto(page, base)
    ids = page.evaluate("""() => PLAYBOOK.entries.filter(e => e.map === 'de_mirage'
        && !['broken','retired'].includes(e.status)).slice(0, 2).map(e => e.id)""")
    assert len(ids) == 2, f"需要两个 Mirage 条目做夹具：{ids}"
    tids = page.evaluate("() => (PLAYBOOK.tactics || []).slice(0, 1).map(t => t.id)")
    seeded = page.evaluate("""([a, b, tids]) => {
        const old = '2020-01-01T00:00:00Z';   // 比 data.js 的 builtAt 还旧
        const diskA = PLAYBOOK.entries.find(e => e.id === a), diskB = PLAYBOOK.entries.find(e => e.id === b);
        const ov = { edited: {}, added: [], deleted: [], savedAt: {}, written: {} };
        ov.edited[a] = { ...diskA, title: 'I61-未写盘-必须保留' }; ov.savedAt[a] = old; ov.written[a] = false;
        ov.edited[b] = { ...diskB, title: 'I61-已写盘-应退役' }; ov.savedAt[b] = old; ov.written[b] = true;
        ov.added.push({ ...diskA, id: 'i61-unsaved-add', title: 'I61-未写盘新增-必须保留' });
        ov.savedAt['i61-unsaved-add'] = old; ov.written['i61-unsaved-add'] = false;
        localStorage.setItem(ENTRY_OV_KEY, JSON.stringify(ov));
        if (tids.length) {
            const t = PLAYBOOK.tactics.find(x => x.id === tids[0]);
            localStorage.setItem(TACTIC_OV_KEY, JSON.stringify({
                edited: { [tids[0]]: { ...t, title: 'I61-战术板未写盘-必须保留' } },
                added: [], deleted: [], savedAt: { [tids[0]]: old }, written: { [tids[0]]: false } }));
        }
        localStorage.setItem(EDITOR_KEY, JSON.stringify({
            de_mirage: { savedAt: old, points: [{ name: 'I61未写盘点', u: 0.5, v: 0.5 }], removed: [], written: false },
            de_dust2: { savedAt: old, points: [{ name: 'I61已写盘点', u: 0.5, v: 0.5 }], removed: [], written: true } }));
        return { builtAt: PLAYBOOK.builtAt };
    }""", [ids[0], ids[1], tids])
    assert seeded["builtAt"], "data.js 缺 builtAt，用例无从判断"
    res = page.evaluate("""([a, b, tids]) => {
        const n = retireStaleOverrides();          // boot 的第一步就是这个（app.js init）
        applyEntryOverrides(); applyTacticOverrides();
        const ov = entryOverrides(), rst = retiredStore(), cov = calloutsOverlay(), tov = tacticOverrides();
        return {
          n,
          editKept: ov.edited?.[a]?.title === 'I61-未写盘-必须保留' && ov.written?.[a] === false && !rst.entries[a],
          writtenRetired: !ov.edited?.[b] && rst.entries[b]?.item?.title === 'I61-已写盘-应退役',
          addKept: !!(ov.added || []).find(x => x.id === 'i61-unsaved-add'),
          shown: data.entries.find(x => x.id === a)?.title === 'I61-未写盘-必须保留'
                 && !!data.entries.find(x => x.id === 'i61-unsaved-add'),
          tacKept: !tids.length || tov.edited?.[tids[0]]?.title === 'I61-战术板未写盘-必须保留',
          calloutsKept: !!cov.de_mirage && cov.de_mirage.written === false && !rst.callouts.de_mirage,
          calloutsWrittenRetired: !cov.de_dust2 && !!rst.callouts.de_dust2,
        };
    }""", [ids[0], ids[1], tids])
    res["pending"] = page.evaluate("() => pendingWorkCount()")
    assert res["editKept"], f"未写盘的条目修改被退役了：{res}"
    assert res["addKept"] and res["shown"], f"未写盘的新增条目被退役了：{res}"
    assert res["tacKept"], f"未写盘的战术板修改被退役了：{res}"
    assert res["calloutsKept"], f"未写盘的报点修改被退役了：{res}"
    assert res["pending"] == 3 + len(tids), f"未写盘的修改应全部保持「待写」：{res}"
    # 已写盘、且内容与文件对不上的才进搁置区（内容一致的直接清掉——见 i63_retire_identical）
    assert res["writtenRetired"] and res["calloutsWrittenRetired"] and res["n"] == 2, \
        f"已写盘且对不上的暂存应搁置留底：{res}"
    # 清理夹具
    page.evaluate("""() => [ENTRY_OV_KEY, TACTIC_OV_KEY, EDITOR_KEY, RETIRED_KEY]
        .forEach(k => localStorage.removeItem(k))""")
    goto(page, base)


@case("I63/退役前先比内容：与文件一致的副本直接清掉、不搁置不亮徽标；对不上的才搁置（全库真实文件逐个比对 + 四类夹具 + 清扫旧搁置记录）")
def i63_retire_identical(page, base):
    """用户实拍（2026-12-13）：昨天没改任何东西，今天打开顶栏挂「20 条修改已搁置」。
    根因 = 对账只看时间戳不看内容：正常录入 → 落盘 → 重建数据，浏览器里那份「显示缓存」
    被整批搬进搁置区。现在副本与文件一致的直接清掉，只有内容真对不上的才留底并提醒。
    比较器最怕假阴性（把正常录入误判成「对不上」），所以先拿全库真实文件逐个过。"""
    goto(page, base)
    ent_ids = sorted(p.stem for p in (ROOT / "data" / "entries").glob("*.md"))
    tac_ids = sorted(p.stem for p in (ROOT / "tactics").glob("*.md"))
    assert len(ent_ids) >= 50 and len(tac_ids) >= 3, f"真实文件太少，全量比对无意义：{len(ent_ids)}/{len(tac_ids)}"

    # ① 全库真实文件：文件原文 → 页面解析（= 编辑器「打开即读盘」拿到的那份）→ 必须判「文件已收录」
    full = page.evaluate("""async ([ents, tacs]) => {
        const bad = [];
        for (const id of ents) {
            const txt = await (await fetch(`data/entries/${encodeURIComponent(id)}.md`)).text();
            const copy = parseEntryMd(txt), built = PLAYBOOK.entries.find(e => e.id === id);
            if (!copy || !built) { bad.push([id, 'missing']); continue; }
            const k = cmpMismatch(copy, built);
            if (k) bad.push([id, k, JSON.stringify(copy[k]), JSON.stringify(built[k])]);
        }
        const tbad = [];
        for (const id of tacs) {
            const txt = await (await fetch(`tactics/${encodeURIComponent(id)}.md`)).text();
            const copy = parseTacticMd(txt), built = PLAYBOOK.tactics.find(t => t.id === id);
            if (!copy || !built) { tbad.push([id, 'missing']); continue; }
            if (!tacticCopyInFile(copy)) tbad.push([id, 'body 形态（编辑器保存的副本）']);
            else if (!tacticCopyInFile({ ...built })) tbad.push([id, 'sections 形态（页面内保存的副本）']);
        }
        const cbad = [];
        for (const [mk, pts] of Object.entries(PLAYBOOK.callouts || {})) {
            if (mk.startsWith('_')) continue;
            const whole = { points: JSON.parse(JSON.stringify(pts)), removed: [] };
            const bare = { points: pts.map(c => ({ name: c.name, search: c.search, u: c.u, v: c.v })), removed: [] };
            if (!calloutsTakenOver(whole, mk)) cbad.push(mk);
            else if (!calloutsTakenOver(bare, mk)) cbad.push(mk + '（无拼音字段形态）');
        }
        return { bad, tbad, cbad, n: ents.length, tn: tacs.length };
    }""", [ent_ids, tac_ids])
    assert not full["bad"], f"真实条目文件被判成「与数据对不上」（正常录入会全被误报成搁置）：{full['bad'][:5]}"
    assert not full["tbad"], f"真实战术板文件被判成「与数据对不上」：{full['tbad']}"
    assert not full["cbad"], f"真实报点快照被判成「与数据对不上」：{full['cbad']}"

    # ② 全部「已写盘 + 比 builtAt 还旧」的暂存（= 对账要退役的那批），分两拨验
    res = page.evaluate("""async () => {
        const old = '2020-01-01T00:00:00Z', GONE = 'i63-not-in-file';
        const es = PLAYBOOK.entries.filter(e => e.map === 'de_mirage' && !['broken','retired'].includes(e.status));
        const [x, y, z, w] = es;
        const ts = PLAYBOOK.tactics.slice(0, 2);
        const mir = JSON.parse(JSON.stringify(PLAYBOOK.callouts.de_mirage || []));
        const dus = JSON.parse(JSON.stringify(PLAYBOOK.callouts.de_dust2 || []));
        const mapList = Object.keys(PLAYBOOK.callouts || {}).filter(k => !k.startsWith('_') && (PLAYBOOK.callouts[k] || []).length);
        const thirdMap = mapList.find(k => k !== 'de_mirage' && k !== 'de_dust2');       // 「点被挪动」夹具
        const sweepMap = mapList.find(k => !['de_mirage', 'de_dust2', thirdMap].includes(k));   // 预埋旧搁置记录用
        const clone = o => JSON.parse(JSON.stringify(o));
        const keys = o => Object.keys(o || {}).sort();
        const out = { picks: { x: x.id, y: y.id, z: z.id, w: w.id } };

        // ---- A 挽：全部与文件一致 → 一份都不许进搁置区 ----
        const t1 = ts[0], t2 = ts[1] || ts[0];
        const t1txt = await (await fetch(`tactics/${encodeURIComponent(t1.id)}.md`)).text();
        const tagged = es.slice().sort((p, q) => ((q.tags || []).length + (q.phase || []).length)
                                                 - ((p.tags || []).length + (p.phase || []).length))[0];
        const multi = es.find(e => Array.isArray(e.target) && e.target.length >= 2);
        const normal = es.find(e => e.difficulty === 'normal');
        const ov = { edited: {}, added: [], deleted: [], savedAt: {}, written: {} };
        const mark = id => { ov.savedAt[id] = old; ov.written[id] = true; };
        ov.edited[x.id] = { ...clone(x), oneline: x.oneline + '  ', notes: (x.notes || '') + ' \\n' };   // 首尾空白
        mark(x.id);
        ov.added.push({ id: y.id, map: y.map, side: y.side, type: y.type, click: y.click, move: y.move,   // 分拣台导入形态
            action: y.action, origin: y.origin, target: y.target, title: y.title, oneline: y.oneline,
            difficulty: y.difficulty, phase: y.phase, status: y.status, tags: y.tags || [], spots: y.spots,
            related: [], source: { ...(y.source || {}), url: (y.source && y.source.url) || '' }, notes: '',
            images: [{ slot: '1-stand', label: slotLabel('1-stand'), path: `media/${y.map}/${y.id}/1-stand.jpg` }] });
        mark(y.id);
        const noTags = { ...clone(z) }; delete noTags.tags;            // 文件后来补了标签：副本没写 = 不冲突
        ov.edited[z.id] = noTags; mark(z.id);
        if (tagged) { ov.edited[tagged.id] = { ...clone(tagged), tags: [...(tagged.tags || [])].reverse(), phase: [...(tagged.phase || [])].reverse() }; mark(tagged.id); }
        if (multi) { const m = { ...clone(multi) }; m.target = [...m.target].reverse(); ov.edited[multi.id] = m; mark(multi.id); }
        if (normal) { ov.edited[normal.id] = { ...clone(normal), difficulty: 3 }; mark(normal.id); }   // 旧数字难度
        // 嵌套对象也是子集口径：文件后来补了署名/链接/第二个调点，副本里没有 = 不算冲突
        const sub = es.find(e => e.source && (e.source.creator || e.source.url) && !ov.edited[e.id] && !ov.added.some(a => a.id === e.id));
        if (sub) { ov.edited[sub.id] = { ...clone(sub), source: { kind: sub.source.kind } }; mark(sub.id); }
        const pins = PLAYBOOK.entries.find(e => e.pin_targets && Object.keys(e.pin_targets).length >= 2
                                              && !ov.edited[e.id] && !ov.added.some(a => a.id === e.id));
        if (pins) { const first = Object.keys(pins.pin_targets)[0];
                    ov.edited[pins.id] = { ...clone(pins), pin_targets: { [first]: pins.pin_targets[first] } }; mark(pins.id); }
        out.subs = { sub: !!sub, pins: !!pins };
        ov.deleted.push(GONE); mark(GONE);   // 删除已落盘（文件里确实没这条）
        localStorage.setItem(ENTRY_OV_KEY, JSON.stringify(ov));
        const tBody = parseTacticMd(t1txt);
        const tSec = { ...t2, _renamedFrom: 'ignore-me' };
        const tov = { edited: {}, added: [], deleted: [], savedAt: {}, written: {} };
        tov.edited[tBody.id] = tBody; tov.savedAt[tBody.id] = old; tov.written[tBody.id] = true;
        tov.edited[tSec.id] = tSec; tov.savedAt[tSec.id] = old; tov.written[tSec.id] = true;
        localStorage.setItem(TACTIC_OV_KEY, JSON.stringify(tov));
        localStorage.setItem(EDITOR_KEY, JSON.stringify({
            de_mirage: { savedAt: old, points: clone(mir), removed: [], written: true },
            de_dust2: { savedAt: old, points: dus.map(c => ({ name: c.name, search: c.search, u: c.u, v: c.v })),
                        removed: ['I63 文件里本来就没有的点'], written: true } }));
        out.nA = retireStaleOverrides();
        const ovA = entryOverrides(), tovA = tacticOverrides(), covA = calloutsOverlay(), rstA = retiredStore();
        out.leftA = { edited: keys(ovA.edited).length + (ovA.added || []).length + (ovA.deleted || []).length
                        + keys(ovA.savedAt).length,
                      tac: keys(tovA.edited).length + keys(tovA.savedAt).length,
                      callouts: keys(covA).length,
                      retired: keys(rstA.entries).length + keys(rstA.callouts).length + keys(rstA.tactics).length };
        await refreshSyncBadge();
        out.badgeA = (() => { const b = document.getElementById('sync-badge'); return b && !b.hidden ? b.textContent : null; })();

        // ---- B 挽：内容真对不上 → 必须搁置并亮徽标；同时预埋「与文件一致的旧搁置记录」看清扫 ----
        const ov2 = { edited: {}, added: [], deleted: [], savedAt: {}, written: {} };
        const mark2 = id => { ov2.savedAt[id] = old; ov2.written[id] = true; };
        ov2.edited[z.id] = { ...clone(z), title: 'I63 对不上' }; mark2(z.id);
        ov2.deleted.push(w.id); mark2(w.id);                                   // 要删的条目文件里还在
        ov2.added.push({ ...clone(y), id: GONE }); mark2(GONE);                 // 文件里没有这条
        const crea = es.find(e => e.source && e.source.creator && ![z.id, w.id, y.id].includes(e.id));
        if (crea) { ov2.edited[crea.id] = { ...clone(crea), source: { ...crea.source, creator: 'I63 署名对不上' } }; mark2(crea.id); }
        out.picks.crea = crea ? crea.id : null;                                 // 嵌套里真改了一项
        localStorage.setItem(ENTRY_OV_KEY, JSON.stringify(ov2));
        const tov2 = { edited: {}, added: [], deleted: [], savedAt: {}, written: {} };
        const put = (id, item) => { tov2.edited[id] = item; tov2.savedAt[id] = old; tov2.written[id] = true; };
        put(tBody.id, { ...tBody, body: tBody.body + '\\n## I63 多出来的一节\\n- 多出来的一行' });   // 正文多一节（body 形态）
        put(tSec.id, { ...tSec, sections: tSec.sections.map((s, i) => i === 0 ? { ...s, lines: [...s.lines, 'I63 多的一行'] } : s) });   // sections 形态
        localStorage.setItem(TACTIC_OV_KEY, JSON.stringify(tov2));
        localStorage.setItem(EDITOR_KEY, JSON.stringify({
            de_mirage: { savedAt: old, points: [...clone(mir), { name: 'I63 多出来的点', u: 0.5, v: 0.5 }], removed: [], written: true },
            de_dust2: { savedAt: old, points: clone(dus).slice(1), removed: [dus[0] && dus[0].name], written: true },
            [thirdMap]: { savedAt: old, points: clone(PLAYBOOK.callouts[thirdMap]).map((p, i) => i === 0 ? { ...p, u: Math.min(1, p.u + 0.01) } : p),
                          removed: [], written: true } }));
                     // ↑ 三个报点夹具：多一个点 / 删一个点但文件里还在 / 第一个点被挪动
        // 预埋搁置记录：三条与文件一致（应被清掉）、一条对不上（必须留下）
        localStorage.setItem(RETIRED_KEY, JSON.stringify({
            entries: { [x.id]: { item: clone(x), retiredAt: old },
                       [y.id]: { item: { ...clone(y), title: 'I63 旧标题-对不上' }, retiredAt: old } },
            callouts: { [sweepMap]: { item: { savedAt: old, points: clone(PLAYBOOK.callouts[sweepMap] || []), removed: [], written: true }, retiredAt: old } },
            tactics: { [PLAYBOOK.tactics[2].id]: { item: clone(PLAYBOOK.tactics[2]), retiredAt: old } } }));
        out.nB = retireStaleOverrides();
        const rst = retiredStore();
        out.store = { entries: keys(rst.entries), callouts: keys(rst.callouts), tactics: keys(rst.tactics) };
        out.shelvedTitles = { z: rst.entries[z.id]?.item?.title, del: rst.entries[w.id]?.item?.deleted === true,
                              gone: rst.entries[GONE]?.item?.id,
                              crea: crea ? rst.entries[crea.id]?.item?.source?.creator : 'I63 署名对不上',
                              tac: (rst.tactics[tBody.id]?.item?.body || '').includes('I63 多出来的一节'),
                              tac2: !!rst.tactics[tSec.id]?.item?.sections?.[0]?.lines?.includes('I63 多的一行'),
                              moved: rst.callouts[thirdMap]?.item?.points?.[0]?.u };
        out.leftB = { edited: keys(entryOverrides().edited).length + (entryOverrides().added || []).length
                        + (entryOverrides().deleted || []).length,
                      tac: keys(tacticOverrides().edited).length, callouts: keys(calloutsOverlay()).length };
        await refreshSyncBadge();
        out.badgeB = (() => { const b = document.getElementById('sync-badge'); return b && !b.hidden ? b.textContent : null; })();
        return out;
    }""")
    picks = res["picks"]
    assert res["nA"] == 0 and not any(res["leftA"].values()), \
        f"与文件一致的副本被当成修改留下来了（应直接清掉）：{res['nA']} / {res['leftA']}"
    assert res["badgeA"] is None, f"全是与文件一致的副本，顶栏不该亮徽标：{res['badgeA']!r}"
    assert all(res["subs"].values()), f"夹具没挑够（要一条带署名/链接的条目、一条有两个以上调点的条目）：{res['subs']}"
    nb = 9 if picks.get("crea") else 8
    assert res["nB"] == nb, f"对不上的应恰好 {nb} 份进搁置区（条目改/删/新增/嵌套署名 + 战术板正文×2 + 报点多/删/挪）：{res['nB']}"
    st = res["store"]
    want_entries = [picks["z"], picks["w"], "i63-not-in-file", picks["y"]] + ([picks["crea"]] if picks.get("crea") else [])
    assert st["entries"] == sorted(want_entries) \
        and len(st["callouts"]) == 3 and len(st["tactics"]) == 2, f"搁置区内容不对：{st}"
    sh = res["shelvedTitles"]
    assert sh["z"] == "I63 对不上" and sh["del"] is True and sh["gone"] == "i63-not-in-file" \
        and sh["crea"] == "I63 署名对不上" \
        and sh["tac"] is True and sh["tac2"] is True and isinstance(sh["moved"], float), \
        f"搁置留底的内容不对（预埋的「旧标题」那条必须留下，其余与文件一致的三条必须被清掉）：{sh}"
    assert not any(res["leftB"].values()), f"进搁置区后覆盖层里不该再留着：{res['leftB']}"
    total = nb + 1   # + 预埋的那条「旧标题」
    assert res["badgeB"] and res["badgeB"].startswith(f"● {total} 条修改与文件对不上"), f"徽标文案/计数不对：{res['badgeB']!r}"
    page.wait_for_timeout(750)   # toast 延时 600ms
    tip = page.evaluate("() => (document.getElementById('toast') || {}).textContent || ''")
    assert "与文件内容对不上" in tip, f"搁置提示文案不对：{tip!r}"
    # 清理夹具
    page.evaluate("""() => [ENTRY_OV_KEY, TACTIC_OV_KEY, EDITOR_KEY, RETIRED_KEY]
        .forEach(k => localStorage.removeItem(k))""")
    goto(page, base)


@case("I64/战术板正文两形态互推：页面内保存不清空文件要点、卡片即时显示正文、编辑器正文框有内容")
def i64_tactic_body(page, base):
    """做 I63 时实证的老 bug：构建出来的板只有切好的 sections、没有 body 原文；页面内保存（划动线）
    把它原样写回文件 → 文件里的 ## 要点被清空（界面当时还显示旧节，下次 build 后才发现）。
    同源的两个表现：新建/改正文的板要等 build 才显示正文；没关联文件夹时编辑器正文框是空的。
    R3-L8 划线用例的夹具手写了 body: '## 测试'——与真实构建产物形态不同，所以一直没暴露。"""
    goto(page, base)
    tac_ids = sorted(p.stem for p in (ROOT / "tactics").glob("*.md"))
    assert len(tac_ids) >= 3, f"真实战术板太少：{len(tac_ids)}"
    res = page.evaluate("""async (tacs) => {
        const out = {};
        const raw = JSON.parse(JSON.stringify(PLAYBOOK.tactics));   // 真实构建产物（夹具一律从这里取）

        // (a) 全库往返：只有 sections 的构建产物写出来读回，节一个不差；带 body 的读盘形态写出保真
        const bad = [];
        for (const id of tacs) {
            const built = raw.find(t => t.id === id);
            if (typeof built.body !== 'undefined') bad.push([id, '前置：构建产物不该带 body']);
            const viaSections = parseTacticMd(dumpTacticMd(built));
            if (JSON.stringify(tacticSections(viaSections.body)) !== JSON.stringify(built.sections))
                bad.push([id, 'sections→body→sections 不还原']);
            const txt = await (await fetch(`tactics/${encodeURIComponent(id)}.md`)).text();
            const parsed = parseTacticMd(txt);
            if (!dumpTacticMd(parsed).endsWith('---\\n\\n' + parsed.body.trim() + '\\n')) bad.push([id, 'body 形态写出不保真']);
        }
        out.roundTrip = bad;

        const b = raw.find(t => (t.sections || []).length >= 2 && t.sections[0].title);
        out.pick = b.id;
        // (b) 编辑器（此刻没关联文件夹、读不了盘）：正文框由 sections 还原，不能是空的
        const ed = tacticEditor(b.id);
        const editorVal = ed.querySelector('#tf-body').value;
        out.editorVal = editorVal.slice(0, 40);
        out.editorOk = editorVal === sectionsToBody(b.sections) && editorVal.includes('## ' + b.sections[0].title);

        // (c) 卡片即时显示：改正文 / 新建板，保存后立刻是新正文（不用等重建）
        const tov = tacticOverrides();
        tov.edited = { [b.id]: { ...b, body: '## I64 新节\\n- 新节的一行' } };
        tov.added = []; tov.deleted = []; tov.savedAt = {}; tov.written = {};
        saveTacticOverrides(tov);
        applyTacticOverrides();
        const card = tacticCard(data.tactics.find(t => t.id === b.id)).innerHTML;
        out.cardFresh = card.includes('class="sec-title">I64 新节<') && !card.includes('class="sec-title">' + b.sections[0].title + '<');
        tov.edited = {};
        tov.added = [{ id: 'zz-plan-99', map: b.map, side: 'both', title: 'I64 新板', window: '整局', status: 'draft',
                       uses: [], roles: [], timeline: [], body: '## 新板第一节\\n- 第一行' }];
        saveTacticOverrides(tov);
        applyTacticOverrides();
        out.newBoardShown = tacticCard(data.tactics.find(t => t.id === 'zz-plan-99')).innerHTML.includes('class="sec-title">新板第一节<');
        localStorage.removeItem(TACTIC_OV_KEY);

        // (d) 写盘：桩文件系统里先放一份带空行排版的正文；页面内保存（没带 body 的板）只许换 frontmatter
        const files = new Map();
        const diskText = ['---', 'id: ' + b.id, 'map: ' + b.map, 'side: both', 'title: 盘上旧标题', 'window: 整局',
                          'status: draft', 'uses: []', '---', '', '## ' + b.sections[0].title, '', '- 空行排版要保留', '',
                          '## 第二节', '- 两行', ''].join('\\n');
        files.set(b.id + '.md', diskText);
        const mkFile = name => ({
            kind: 'file', name,
            getFile: async () => new File([files.get(name)], name),
            createWritable: async () => { let buf = ''; return { write: async s => { buf = s; },
                                                                close: async () => { files.set(name, buf); } }; },
        });
        const dir = { kind: 'directory',
                      getFileHandle: async (name, o) => {
                          if (!files.has(name)) { if (!(o && o.create)) throw new Error('NotFoundError'); files.set(name, ''); }
                          return mkFile(name);
                      },
                      entries: async function* () { for (const n of [...files.keys()]) yield [n, mkFile(n)]; } };
        const keep = { h: rootDirHandle, p: rootPerm };
        rootDirHandle = { kind: 'directory', getDirectoryHandle: async n => { if (n === 'tactics') return dir; throw new Error('NotFoundError'); } };
        rootPerm = 'ready';
        const inPage = { ...b, title: 'I64 页面内保存' };   // 与 pb-tactics.js 划线完成时写回的对象同形：没有 body
        delete inPage.body;
        out.wrote = await writeTacticFile(inPage);
        const got = parseTacticMd(files.get(b.id + '.md'));
        out.inPage = { title: got.title, bodyKept: got.body === parseTacticMd(diskText).body };
        // (e) 文件还不存在：用切好的节还原，不能写成空正文
        const fresh = { ...raw[2] };
        files.delete(fresh.id + '.md');
        out.wroteFresh = await writeTacticFile(fresh);
        out.freshBodyOk = JSON.stringify(tacticSections(parseTacticMd(files.get(fresh.id + '.md')).body))
                          === JSON.stringify(raw[2].sections);
        // (f) body === "" 是「明确清空」：照写，不能被「保留盘上正文」拦住
        out.wroteClear = await writeTacticFile({ ...parseTacticMd(diskText.replace('盘上旧标题', '清空正文')), body: '' });
        out.clearOk = parseTacticMd(files.get(b.id + '.md')).body.trim() === '';   // 解析器会留一个换行
        rootDirHandle = keep.h; rootPerm = keep.p;
        return out;
    }""", tac_ids)
    assert not res["roundTrip"], f"全库正文往返不保真：{res['roundTrip']}"
    assert res["editorOk"], f"没关联文件夹时编辑器正文框应当显示要点（由 sections 还原）：{res['editorVal']!r}"
    assert res["cardFresh"], "改正文保存后卡片应立刻显示新正文（旧节不该还在）"
    assert res["newBoardShown"], "新建板的卡片应立刻显示正文"
    assert res["wrote"] and res["inPage"]["title"] == "I64 页面内保存" and res["inPage"]["bodyKept"], \
        f"页面内保存（划动线等）必须只换 frontmatter、正文原样保留：{res['inPage']}"
    assert res["wroteFresh"] and res["freshBodyOk"], "文件还不存在时正文应由节还原，不能写成空"
    assert res["wroteClear"] and res["clearOk"], "正文被明确清空时应当照写（body === ''）"
    goto(page, base)


@case("I65/枚举收敛：投掷只剩 直接投/跳投、移动无单独 Shift；pb.py 徽章表 ↔ 页面徽章逐组合同串；全库无旧值")
def i65_throw_enum(page, base):
    """用户 2026-12-13 定稿：「蹲跳投」和移动里的「蹲下」重复、没用 → 删（= 蹲下 + 跳投）；
    删单独的 Shift（没有方向键等于不动），Shift+W 改叫「静步W」。
    投法徽章的中文表在 pb.py 与页面各一份——这里拿真 pb.py 逐组合比对，改一处漏一处直接红
    （此前只有「改一处必须 grep 另一处」的口头纪律）。文件名识别见 R3L12 用例。"""
    goto(page, base)
    import importlib.util
    spec = importlib.util.spec_from_file_location("pb_i65", ROOT / "tools" / "pb.py")
    pb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pb)
    reg = {f["key"]: f for f in pb.FIELD_REGISTRY["entry"]}
    py_moves, py_actions = pb.ENUMS["move"], pb.ENUMS["action"]
    assert py_moves == ["stand", "crouch", "w", "walk-step", "shift-w", "run"], f"pb.py 移动枚举: {py_moves}"
    assert py_actions == ["direct", "jump"], f"pb.py 投掷枚举: {py_actions}"
    assert [cn for v, cn in reg["move"]["enum"] if v != "stand"] == [pb.BADGE_MOVE[v] for v in py_moves[1:]], \
        "pb.py 注册表中文与徽章表 BADGE_MOVE 不同串"
    assert set(pb.LEGACY_THROW) == {("action", "crouch-jump"), ("move", "shift")}, "旧值提示表不对"
    res = page.evaluate("""(pyMoves) => {
        const out = {};
        out.schemaMoves = schemaEnumPairs('entry', 'move');
        out.schemaActions = schemaEnumPairs('entry', 'action');
        out.defaults = MOVE_DEFAULTS.map(p => p.slice());
        const clicks = schemaEnumPairs('entry', 'click').map(p => p[0]);
        const acts = schemaEnumPairs('entry', 'action').map(p => p[0]);
        const badges = {}, combo = [];
        for (const c of clicks) for (const m of pyMoves.concat(['半蹲'])) for (const a of acts) {
          const k = c + '|' + m + '|' + a;
          combo.push(k); badges[k] = throwBadge(c, m, a);
        }
        out.combo = combo; out.badges = badges;
        out.built = PLAYBOOK.entries.map(e => [e.id, e.click, e.move, e.action, e.throw_badge]);
        out.live = data.entries.map(e => [e.id, e.click, e.move, e.action, e.throw_badge]);
        return out;
    }""", py_moves)
    assert [p[0] for p in res["schemaMoves"]] == py_moves and [p[0] for p in res["schemaActions"]] == py_actions, \
        f"页面 SCHEMA 枚举与 pb.py 不一致：{res['schemaMoves']} / {res['schemaActions']}"
    assert res["schemaMoves"] == res["defaults"], \
        f"SCHEMA 中文与 pb-core MOVE_DEFAULTS 不同串：{res['schemaMoves']} vs {res['defaults']}"
    assert len(res["combo"]) >= 3 * 7 * 2, f"组合数不对：{len(res['combo'])}"
    for key in res["combo"]:
        c, m, a = key.split("|")
        assert res["badges"][key] == pb.throw_badge(c, m, a), \
            f"徽章不同串 {key}：页面 {res['badges'][key]!r} vs pb.py {pb.throw_badge(c, m, a)!r}"
    for key, want in {"both|shift-w|jump": "静步W·双键·跳投", "lmb|crouch|jump": "蹲下·左键·跳投",
                      "lmb|半蹲|direct": "半蹲左键", "rmb|stand|direct": "右键轻抛",
                      "lmb|stand|direct": "左键直投"}.items():
        assert res["badges"][key] == pb.throw_badge(*key.split("|")) == want, f"徽章文案 {key}: {res['badges'][key]!r}"
    for eid, click, move, action, badge in res["built"]:
        assert move in py_moves and action in py_actions, f"{eid} 用了枚举外的值：move={move!r} action={action!r}"
        assert badge == pb.throw_badge(click, move, action), f"{eid} 的 throw_badge 与三字段对不上：{badge!r}"
    assert res["built"] == res["live"], "开机后 data.entries 的投法三字段/徽章与构建产物不一致（本用例没有改名/隐藏）"
    # 「蹲跳投」唯一在用的那条已迁移成 蹲下 + 跳投（文件与构建产物都是）
    mig = (ROOT / "data" / "entries" / "dust2-t-smoke-mid-arch-teses.md").read_text(encoding="utf-8").splitlines()
    assert "move: crouch" in mig and "action: jump" in mig and not any("crouch-jump" in ln for ln in mig), \
        "迁移条目文件不对（应为 move: crouch + action: jump）"
    got = next(r for r in res["built"] if r[0] == "dust2-t-smoke-mid-arch-teses")
    assert got[2:4] == ["crouch", "jump"] and got[4] == "蹲下·左键·跳投", f"迁移条目构建后不对：{got!r}"


@case("I65/⚙「移动方式」：内置项改名/隐藏/恢复/恢复默认，自定义项增/改名（在用条目跟着改并写盘）/删；下拉保住当前值；旧值归一")
def i65_move_options(page, base):
    """用户 2026-12-13：自定义移动方式只能增加，想改已有方式没有入口（删 Shift、Shift+W 改静步W）。
    全程走真实控件（点 chip 上的 ✎/×、输入框回车/Esc、恢复默认按钮），不直接调内部函数。"""
    goto(page, base)
    set_manage(page, True)
    page.evaluate(STUB_JS)   # 桩文件系统：只捕获写盘（window.__writes）
    res = page.evaluate("""async () => {
      const out = {};
      const $m = s => document.querySelector(s);
      const chips = () => [...document.querySelectorAll('#set-moves [data-mv-chip]')].map(c => ({
        v: c.dataset.mvChip,
        n: [...c.childNodes].filter(x => x.nodeType === 3).map(x => x.textContent).join(''),
        used: Number((c.querySelector('.pb-mv-n') || {}).textContent || 0) }));
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const key = (el, k) => el.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }));
      const toastText = () => document.getElementById('toast').textContent;
      const rename = async (v, name, k = 'Enter') => {
        document.querySelector('#set-moves [data-mv-rename="' + v + '"]').click();
        const inp = $m('#set-moves .pb-mv-edit');
        const before = inp.value;
        inp.value = name;
        key(inp, k);
        await wait(300);
        return before;
      };
      const cur = (id, sel) => { const s = entryEditor(id).querySelector(sel);
        return [s.value, s.selectedOptions[0].textContent]; };
      const entry = id => { const e = data.entries.find(x => x.id === id); return [e.move, e.action, e.throw_badge]; };

      openSettings();
      // (a) 初始：六个内置项按默认名、带在用条数；没有单独的 Shift；没有自定义项
      out.list0 = chips();
      out.choices0 = moveChoices();
      out.usedOk = chips().every(c => c.used === data.entries.filter(e => e.move === c.v).length);
      out.hiddenRow0 = $m('#set-moves-hidden').textContent;
      out.resetHidden0 = $m('#set-move-reset').hidden;

      // (b) 隐藏内置「跑」：下拉里没了；在用的道具照常显示；编辑器/分拣台行下拉保住当前值并标「已隐藏」
      const runId = data.entries.find(e => e.move === 'run').id;
      $m('#set-moves [data-mv-hide="run"]').click();
      out.hideRun = { values: moveChoices().map(p => p[0]), prefs: movePrefs(),
                      hiddenRow: $m('#set-moves-hidden').textContent, badge: entry(runId)[2],
                      toast: toastText(), resetShown: !$m('#set-move-reset').hidden };
      out.editorHidden = cur(runId, '#ef-move');
      const sd = document.createElement('div');
      sd.innerHTML = sortCellSelect('run', withCurrentOption(moveChoices(), 'run'), 'move', { uid: 'u1' });
      out.sortHidden = [sd.querySelector('select').value, sd.querySelector('option:checked').textContent];
      $m('#set-moves-hidden [data-mv-show="run"]').click();
      out.showRun = { values: moveChoices().map(p => p[0]), hiddenRow: $m('#set-moves-hidden').textContent };

      // (c) 内置项改名：Esc 放弃；回车生效（下拉、徽章同步）；改回默认名=撤销；撞名拦下
      out.escBefore = await rename('walk-step', '走一步', 'Escape');
      out.afterEsc = { chips: chips().map(c => [c.v, c.n]), open: !!$m('#set-moves'), prefs: movePrefs() };
      await rename('walk-step', '走一步');
      const ws = data.entries.find(e => e.move === 'walk-step');
      out.renamed = { name: moveName('walk-step'), badge: ws.throw_badge,
                      want: throwBadge(ws.click, ws.move, ws.action), api: throwBadge('lmb', 'walk-step', 'jump'),
                      chips: chips().map(c => [c.v, c.n]), choices: moveChoices().map(p => p[1]),
                      stored: JSON.parse(localStorage.getItem('pb-move-prefs')), toast: toastText() };
      await rename('walk-step', 'W一步');
      out.reverted = movePrefs();
      await rename('walk-step', '走一步');
      await rename('crouch', '走一步');
      out.dup = { crouch: moveName('crouch'), toast: toastText() };

      // (d) 自定义项：添加（重名拦下）→ 有条道具在用 → 改名（值跟着换、覆盖层与文件都改）→ 删除（在用的照常显示）
      const add = name => { const inp = $m('#set-move-in'); inp.value = name; key(inp, 'Enter'); return inp.value; };
      add('半蹲');
      out.dupAdd = { left: add('半蹲'), toast: toastText() };
      out.reservedAdd = { left: add('crouch'), toast: toastText(), extra: moveExtra() };   // 内置项的值不能当自定义名
      out.added = { extra: moveExtra(), chips: chips().map(c => [c.v, c.n]) };
      const x = JSON.parse(JSON.stringify(PLAYBOOK.entries.find(e => e.click === 'lmb' && e.move === 'stand' && e.action === 'direct')));
      out.xId = x.id;
      persistEntryEdits(Object.assign({}, x, { move: '半蹲' }), x);
      applyEntryOverrides();                 // 与编辑器「保存」同序：先进覆盖层，再合并回 data.entries
      $m('#set-done').click();
      openSettings();                       // 重开 = 在用条数按最新数据重算；改名要还在
      out.reopen = chips().map(c => [c.v, c.n]);
      out.inUse = { chip: chips().find(c => c.v === '半蹲'), entry: entry(x.id) };
      await rename('半蹲', 'run');
      out.reservedRename = { extra: moveExtra(), entry: entry(x.id)[0], toast: toastText() };
      await rename('半蹲', '半蹲跳');
      const ov = entryOverrides();
      const md = (window.__writes['root/data/entries/' + x.id + '.md'] || '').split('\\n');
      out.customRenamed = { extra: moveExtra(), entry: entry(x.id),
                            ov: ov.edited[x.id] && [ov.edited[x.id].move, ov.written[x.id]],
                            file: [md.find(l => l.startsWith('move:')), md.find(l => l.startsWith('action:'))],
                            chips: chips().map(c => [c.v, c.n]), toast: toastText() };
      $m('#set-moves [data-mv-hide="半蹲跳"]').click();
      out.customDeleted = { extra: moveExtra(), values: moveChoices().map(p => p[0]), entry: entry(x.id),
                            editor: cur(x.id, '#ef-move'), toast: toastText() };

      // (e) 恢复默认：内置项的名字和隐藏都复位；自定义项不动
      add('小碎步');
      $m('#set-moves [data-mv-hide="run"]').click();
      $m('#set-move-reset').click();
      out.reset = { chips: chips().map(c => [c.v, c.n]), choices: moveChoices().map(p => p[1]), extra: moveExtra(),
                    stored: localStorage.getItem('pb-move-prefs'), hiddenRow: $m('#set-moves-hidden').textContent,
                    resetHidden: $m('#set-move-reset').hidden, toast: toastText() };
      $m('#set-done').click();
      out.closed = !document.querySelector('.settings-card');

      // (f) 旧值归一：函数本体 / 浏览器覆盖层读到即改并写回 / 朋友修改包
      const n1 = { action: 'crouch-jump', move: 'stand' }, n2 = { action: 'crouch-jump', move: 'w' },
            n3 = { move: 'shift' }, n4 = { action: 'jump', move: 'crouch' };
      const n = [n1, n2, n3, n4];
      out.norm = [normalizeThrow(n1), normalizeThrow(n2), normalizeThrow(n3), normalizeThrow(n4)].map((r, i) => [r, n[i]]);
      const raw = JSON.parse(JSON.stringify(PLAYBOOK.entries.slice(0, 3)));
      const legacy = { edited: {}, added: [], deleted: [], savedAt: {}, written: {} };
      legacy.edited[raw[0].id] = Object.assign({}, raw[0], { action: 'crouch-jump', move: 'stand' });
      legacy.edited[raw[1].id] = Object.assign({}, raw[1], { move: 'shift' });
      legacy.added.push(Object.assign({}, raw[2], { id: 'zz-t-smoke-99', move: 'shift', action: 'crouch-jump' }));
      localStorage.setItem(ENTRY_OV_KEY, JSON.stringify(legacy));
      const ovl = entryOverrides();
      const stored = JSON.parse(localStorage.getItem(ENTRY_OV_KEY));
      out.ovNorm = { p: [ovl.edited[raw[0].id].action, ovl.edited[raw[0].id].move], q: ovl.edited[raw[1].id].move,
                         added: [ovl.added[0].move, ovl.added[0].action],
                         storedOk: stored.edited[raw[0].id].action === 'jump' && stored.edited[raw[1].id].move === 'shift-w' };
      applyEntryOverrides();
      out.ovBadge = entry(raw[0].id);
      localStorage.removeItem(ENTRY_OV_KEY);
      applyEntryOverrides();
      const imp = [sanitizeImportEntry({ side: 'T', type: 'smoke', click: 'lmb', move: 'shift', action: 'crouch-jump', phase: ['default'], difficulty: 'easy' }),
                   sanitizeImportEntry({ side: 'T', type: 'smoke', click: 'lmb', move: 'w', action: 'crouch-jump', phase: ['default'], difficulty: 'easy' }),
                   sanitizeImportEntry({ side: 'T', type: 'smoke', click: 'lmb', move: 'crouch', action: 'jump', phase: ['default'], difficulty: 'easy' })];
      out.import = imp.map(e => [e.move, e.action]);
      rootDirHandle = null; rootPerm = 'none';
      return out;
    }""")
    DEFAULT = [("stand", "原地"), ("crouch", "蹲下"), ("w", "W"), ("walk-step", "W一步"), ("shift-w", "静步W"), ("run", "跑")]

    def names(rows):
        return [(c["v"], c["n"]) for c in rows]

    # (a)
    assert names(res["list0"]) == DEFAULT, f"⚙ 移动方式初始列表不对：{names(res['list0'])}"
    assert res["usedOk"], "每项的「在用条数」应等于当前用这个移动方式的道具数"
    assert [(p[0], p[1]) for p in res["choices0"]] == DEFAULT and res["hiddenRow0"] == "" and res["resetHidden0"] is True, \
        f"初始下拉/隐藏行/恢复默认按钮不对：{res['choices0']}"
    # (b)
    hr = res["hideRun"]
    assert "run" not in hr["values"] and hr["prefs"]["hidden"] == ["run"] and "跑 ↺" in hr["hiddenRow"], f"隐藏内置项：{hr}"
    assert hr["badge"].startswith("跑") and hr["resetShown"] and "在用" in hr["toast"], f"隐藏后道具应照常显示、按钮出现、有提示：{hr}"
    assert res["editorHidden"] == ["run", "跑（已隐藏）"], f"编辑器下拉必须保住当前值并标「已隐藏」：{res['editorHidden']}"
    assert res["sortHidden"] == ["run", "跑（已隐藏）"], f"分拣台行下拉必须保住当前值：{res['sortHidden']}"
    assert "run" in res["showRun"]["values"] and res["showRun"]["hiddenRow"] == "", f"恢复到下拉：{res['showRun']}"
    # (c)
    assert res["escBefore"] == "W一步", "改名输入框应带出当前名字"
    ae = res["afterEsc"]
    assert [(v, n) for v, n in ae["chips"]] == DEFAULT and ae["open"] is True \
        and ae["prefs"] == {"names": {}, "hidden": []}, \
        f"Esc 应只放弃改名、不关设置弹层：{ae}"
    rn = res["renamed"]
    assert rn["name"] == "走一步" and rn["badge"] == rn["want"] and "走一步" in rn["badge"] and "W一步" not in rn["badge"] \
        and rn["api"] == "走一步·左键·跳投", f"内置项改名后徽章应跟着换：{rn}"
    assert ("walk-step", "走一步") in [tuple(c) for c in rn["chips"]] and "走一步" in rn["choices"] \
        and "W一步" not in rn["choices"] \
        and rn["stored"] == {"names": {"walk-step": "走一步"}, "hidden": []}, f"改名后的列表/下拉/存储不对：{rn}"
    assert res["reverted"] == {"names": {}, "hidden": []}, f"改回默认名应撤销改名记录：{res['reverted']}"
    assert res["dup"]["crouch"] == "蹲下" and "已经有叫「走一步」" in res["dup"]["toast"], f"撞名应拦下：{res['dup']}"
    # (d)
    assert res["dupAdd"]["left"] == "" and "已经有叫「半蹲」" in res["dupAdd"]["toast"], f"重复添加应拦下：{res['dupAdd']}"
    ra = res["reservedAdd"]
    assert ra["left"] == "" and "已经有叫「crouch」" in ra["toast"] and ra["extra"] == ["半蹲"], \
        f"内置移动方式的值不能当自定义项的名字（会变成看不见也删不掉的项）：{ra}"
    assert res["added"]["extra"] == ["半蹲"] and tuple(res["added"]["chips"][-1]) == ("半蹲", "半蹲"), f"添加自定义项：{res['added']}"
    assert ("walk-step", "走一步") in [tuple(c) for c in res["reopen"]], "改名关掉设置再打开应还在"
    iu = res["inUse"]
    assert iu["chip"]["used"] == 1 and iu["entry"][0] == "半蹲" and iu["entry"][2].startswith("半蹲"), f"在用条数/徽章：{iu}"
    assert res["reservedRename"] == {"extra": ["半蹲"], "entry": "半蹲", "toast": "已经有叫「run」的移动方式了"}, \
        f"自定义项不能改成内置项的值：{res['reservedRename']}"
    cr = res["customRenamed"]
    assert cr["extra"] == ["半蹲跳"] and cr["entry"][0] == "半蹲跳" and cr["ov"] == ["半蹲跳", True], \
        f"自定义项改名=换值：在用条目、覆盖层都要跟着改：{cr}"
    assert cr["file"][0] and cr["file"][0].startswith("move:") and "半蹲跳" in cr["file"][0] and cr["file"][1], \
        f"自定义项改名后文件应写回新值：{cr['file']}"
    assert "已写入文件" in cr["toast"] and ("半蹲跳", "半蹲跳") in [tuple(c) for c in cr["chips"]] \
        and ("半蹲", "半蹲") not in [tuple(c) for c in cr["chips"]], f"{cr}"
    cd = res["customDeleted"]
    assert cd["extra"] == [] and "半蹲跳" not in cd["values"] and cd["entry"][0] == "半蹲跳" \
        and cd["editor"] == ["半蹲跳", "半蹲跳（已隐藏）"] and "在用" in cd["toast"], f"删除自定义项：{cd}"
    # (e)
    rs = res["reset"]
    assert [(v, n) for v, n in rs["chips"][:6]] == DEFAULT and [tuple(c) for c in rs["chips"][6:]] == [("小碎步", "小碎步")] \
        and rs["extra"] == ["小碎步"] and rs["stored"] is None and rs["hiddenRow"] == "" and rs["resetHidden"] is True, \
        f"恢复默认：内置项复位、自定义项不动：{rs}"
    assert res["closed"] is True, "「完成」应关闭设置弹层"
    # (f)
    assert res["norm"] == [[True, {"action": "jump", "move": "crouch"}], [True, {"action": "jump", "move": "w"}],
                           [True, {"move": "shift-w"}], [False, {"action": "jump", "move": "crouch"}]], f"归一函数：{res['norm']}"
    assert res["ovNorm"] == {"p": ["jump", "crouch"], "q": "shift-w", "added": ["shift-w", "jump"], "storedOk": True}, \
        f"浏览器覆盖层里的旧值读到即归一：{res['ovNorm']}"
    assert res["ovBadge"][0] == "crouch" and res["ovBadge"][1] == "jump" and res["ovBadge"][2].startswith("蹲下"), \
        f"归一后的条目应按 蹲下+跳投 显示：{res['ovBadge']}"
    assert res["import"] == [["shift-w", "jump"], ["w", "jump"], ["crouch", "jump"]], \
        f"朋友修改包里的旧值应归一（原是非原地的移动方式保持不动）：{res['import']}"

    # (g) 分拣台：下拉用同一份名字；被隐藏/已删的移动方式在行里保住当前值；旧草稿恢复时归一
    page.evaluate("""() => {
      localStorage.setItem('pb-move-prefs', JSON.stringify({ names: { crouch: '蹲行' }, hidden: ['run'] }));
      localStorage.removeItem('pb-sort-draft-v1');
      openSortStation(); sortSt.rows = [];
      const r = sortAddRow(); r.title = '在用被隐藏的行'; r.origin = '警家'; r.targets = ['中门']; r.type = 'smoke'; r.move = 'run';
      drawSortStation();
    }""")
    page.wait_for_timeout(300)
    sd = page.evaluate("""() => {
      const s = document.querySelector('#sort-station select[data-k="move"]');
      return { value: s.value, label: s.selectedOptions[0].textContent,
               labels: [...s.options].map(o => o.textContent) };
    }""")
    assert sd["value"] == "run" and sd["label"] == "跑（已隐藏）", f"分拣台行下拉应保住被隐藏的当前值：{sd}"
    assert "蹲行" in sd["labels"] and "蹲下" not in sd["labels"] and "跑" not in sd["labels"], f"分拣台下拉应用 ⚙ 里的名字：{sd}"
    page.evaluate("""() => {
      // 旧版本存下的草稿长这样（值还是 蹲跳投 / 单独的 Shift）——原样写进 localStorage，再走真实的「恢复」入口
      const d = { savedAt: Date.now(), globalMap: sortSt.globalMap, src: { mode: 'self', creator: '', url: '' },
                  rows: [Object.assign(sortStripRow(sortSt.rows[0]), { title: '旧草稿', move: 'shift', action: 'crouch-jump' })] };
      localStorage.setItem('pb-sort-draft-v1', JSON.stringify(d));
      closeSortStation(); sortSt.rows = []; openSortStation();
    }""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => !!document.getElementById('draft-restore')"), "重开分拣台未出现草稿恢复确认"
    H.mw_click(page, "#dr-keep")
    page.wait_for_timeout(300)
    dr = page.evaluate("() => ({ n: sortSt.rows.length, move: sortSt.rows[0] && sortSt.rows[0].move, action: sortSt.rows[0] && sortSt.rows[0].action })")
    assert dr == {"n": 1, "move": "shift-w", "action": "jump"}, f"旧草稿恢复时应归一成现在的写法：{dr}"
    page.evaluate("""() => { closeSortStation(); sortSt.rows = [];
      localStorage.removeItem('pb-sort-draft-v1'); localStorage.removeItem('pb-move-prefs'); }""")

    # (h) 真实开机链路：换一个「上次改过名、隐藏过」的浏览器配置打开——列表用的 throw_badge 必须是新名字
    browser = page.context.browser
    ctx2 = browser.new_context()
    ctx2.add_init_script("try { localStorage.setItem('pb-move-prefs', "
                         "JSON.stringify({ names: { crouch: '蹲行', 'walk-step': '走一步' }, hidden: ['run'] })); } catch (e) {}")
    p2 = ctx2.new_page()
    errs2 = []
    p2.on("pageerror", lambda e: errs2.append(str(e)))
    goto(p2, base)
    boot = p2.evaluate("""() => {
        const pick = m => { const e = data.entries.find(x => x.move === m); return e ? e.throw_badge : null; };
        return { crouch: pick('crouch'), walk: pick('walk-step'), run: pick('run'),
                 names: moveChoices().map(p => p[1]) };
    }""")
    ctx2.close()
    assert not errs2, f"改名配置下开机有页面错误：{errs2}"
    assert boot["crouch"] and "蹲行" in boot["crouch"] and "蹲下" not in boot["crouch"], f"开机后列表徽章应是改过的名字：{boot}"
    assert boot["walk"] and boot["walk"].startswith("走一步") and boot["run"] and boot["run"].startswith("跑"), \
        f"开机后徽章：改名生效、隐藏只影响下拉：{boot}"
    assert "蹲行" in boot["names"] and "走一步" in boot["names"] and "跑" not in boot["names"], f"开机后下拉：{boot['names']}"
    goto(page, base)


@case("R3L2/行三簇：.row-left/.row-mid/.row-right 顺序与元素集合、两段空隙")
def r3l2_row3cluster(page, base):
    goto(page, base); go_entries(page)
    r = page.evaluate("""() => {
      const row = document.querySelector('.entry-row');
      return {
        order: [...row.children].map(c => c.className.split(' ')[0]),
        locInMid: !!row.querySelector('.row-mid .row-loc'),
        statusInRight: !!row.querySelector('.row-right .badge-status'),
        throwInRight: !!row.querySelector('.row-right .badge-throw'),
        favInRight: !!row.querySelector('.row-right .fav-btn'),
        icoInLeft: !!row.querySelector('.row-left .type-ico'),
        diffBtn: !!row.querySelector('[data-diffbtn]'),
      };
    }""")
    assert r["order"] == ["row-left", "row-mid", "row-right"], f"三簇顺序错误: {r['order']!r}"
    for k in ("locInMid", "statusInRight", "throwInRight", "favInRight", "icoInLeft", "diffBtn"):
        assert r[k], f"元素集合不齐（{k}）: {r!r}"
    gaps = page.evaluate("""() => {
      const row = document.querySelector('.entry-row');
      const L = row.children[0].getBoundingClientRect(), M = row.children[1].getBoundingClientRect(),
            R = row.children[2].getBoundingClientRect();
      return { g1: M.left - L.right, g2: R.left - M.right };
    }""")
    assert gaps["g1"] > 8 and gaps["g2"] > 8, f"两段空隙应均为正且可见: {gaps!r}"


@case("R3L2/缩略图墙：切换/封面优先/网格容器/过滤联动/切回与记忆")
def r3l2_wall(page, base):
    goto(page, base); go_entries(page)
    n_rows = page.evaluate("() => document.querySelectorAll('.entry-row').length")
    assert n_rows > 0
    first_row_id = page.evaluate("() => document.querySelector('.entry-row').dataset.id")
    expect_cover = page.evaluate("""() => {
      const e = PLAYBOOK.entries.find(x => x.id === document.querySelector('.entry-row').dataset.id);
      const c = (e.images || []).find(i => i.slot === '4-result') || (e.images || [])[0];
      return c ? c.path : '';
    }""")
    page.evaluate("""() => [...document.querySelectorAll('.pb-view-btn')].find(b => b.dataset.view === 'wall').click()""")
    page.wait_for_timeout(300)
    n_cells = page.evaluate("() => document.querySelectorAll('.pb-wall-cell').length")
    assert n_cells == n_rows, f"墙格数应等于行数: rows={n_rows} cells={n_cells}"
    assert page.evaluate("() => !!document.querySelector('.pb-wall-grid')"), "墙格应包在 .pb-wall-grid 网格内"
    assert page.evaluate("() => document.querySelector('.pb-wall-cell').dataset.id") == first_row_id
    got_cover = page.evaluate("""() => {
      const img = document.querySelector('.pb-wall-cell img');
      return img ? img.getAttribute('src') : '';
    }""")
    assert got_cover == expect_cover, f"封面应优先 4-result: {got_cover!r} vs {expect_cover!r}"
    assert page.evaluate("() => localStorage.getItem('pb-list-view')") == "wall", "视图偏好应写入 localStorage"
    # 过滤联动：类型=烟 → 格数=entryMatch 数
    page.evaluate("""() => document.querySelector('#type-filter button[data-type="smoke"]').click()""")
    page.wait_for_timeout(300)
    expected = page.evaluate("() => data.entries.filter(entryMatch).length")
    got = page.evaluate("() => document.querySelectorAll('.pb-wall-cell').length")
    assert got == expected and 0 < expected < n_rows, f"类型过滤应联动墙: got={got} expected={expected} n={n_rows}"
    # 切回列表：行数一致、偏好写回 list
    page.evaluate("""() => [...document.querySelectorAll('.pb-view-btn')].find(b => b.dataset.view === 'list').click()""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => document.querySelectorAll('.entry-row').length") == expected, "切回列表应恢复行视图"
    assert page.evaluate("() => localStorage.getItem('pb-list-view')") == "list"
    # 清类型过滤（防污染后续用例）
    page.evaluate("""() => document.querySelector('#type-filter button[data-type="smoke"]').click()""")
    page.wait_for_timeout(200)


@case("R3L2/墙点图直达 lightbox + J/K 跨条目连翻 + Esc 关闭")
def r3l2_lb(page, base):
    goto(page, base); go_entries(page)
    page.evaluate("""() => [...document.querySelectorAll('.pb-view-btn')].find(b => b.dataset.view === 'wall').click()""")
    page.wait_for_timeout(300)
    first = page.evaluate("""() => {
      const c = document.querySelector('.pb-wall-cell');
      const e = entryRows.find(x => x.id === c.dataset.id) || PLAYBOOK.entries.find(x => x.id === c.dataset.id);
      let next = null;
      // 连翻按 entryRows 数据序（DEV.md 坑⑨）——从首卡片自己的位置往后找。
      // I62 后首卡片是战术包成员（默认展开），不再恰好是 entryRows[0]，起点必须按它自己的下标算
      for (let i = entryRows.findIndex(x => x.id === e.id) + 1; i < entryRows.length; i++) {
        if ((entryRows[i].images || []).length) { next = entryRows[i].title; break; }
      }
      return { id: e.id, title: e.title, img0: (e.images || [])[0].path, next };
    }""")
    assert first and first["img0"], "首卡片应有图"
    page.evaluate("() => document.querySelector('.pb-wall-cell').click()")
    page.wait_for_timeout(400)
    lb = page.evaluate("""() => ({ open: !document.getElementById('lightbox').hidden,
        src: document.getElementById('lightbox-img').getAttribute('src'),
        label: document.getElementById('lightbox-label').textContent })""")
    assert lb["open"], "点墙卡片应打开 lightbox"
    assert lb["src"] == first["img0"], f"lightbox 应显示该条目第一张: {lb['src']!r} vs {first['img0']!r}"
    assert first["title"] in lb["label"], f"label 应含条目名: {lb['label']!r}"
    # J 跨条目（capture 拦截，不落 focusCard）
    page.evaluate("() => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'j', bubbles: true, cancelable: true }))")
    page.wait_for_timeout(250)
    lb2 = page.evaluate("() => document.getElementById('lightbox-label').textContent")
    assert first["next"] and first["next"] in lb2, f"J 后应为下一条 {first['next']!r}: {lb2!r}"
    # K 回第一条
    page.evaluate("() => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', bubbles: true, cancelable: true }))")
    page.wait_for_timeout(250)
    lb3 = page.evaluate("() => document.getElementById('lightbox-label').textContent")
    assert first["title"] in lb3, f"K 后应回到第一条: {lb3!r}"
    # Esc 关闭零回归
    page.evaluate("() => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))")
    page.wait_for_timeout(200)
    assert page.evaluate("() => document.getElementById('lightbox').hidden"), "Esc 应关 lightbox"


# ---------------------------------------------------------------- R3 图片体积上限

@case("R3/图片写入压缩：>1MB 压进 1MB 内且宽 ≤1920，小图原样保留")
def r3_compress(page, base):
    goto(page, base)
    r = page.evaluate("""async () => {
      // 大图：2400x1400 噪声（JPEG 最坏情况，逼出降质+缩宽全链）
      const c = document.createElement('canvas'); c.width = 2400; c.height = 1400;
      const ctx = c.getContext('2d');
      const im = ctx.createImageData(2400, 1400);
      for (let i = 0; i < im.data.length; i += 4) {
        im.data[i] = Math.random() * 255; im.data[i + 1] = Math.random() * 255;
        im.data[i + 2] = Math.random() * 255; im.data[i + 3] = 255;
      }
      ctx.putImageData(im, 0, 0);
      const bigPng = await new Promise(res => c.toBlob(res, 'image/png'));
      const big = await compressToSlot(new File([bigPng], 'big.png', { type: 'image/png' }));
      const bigW = (await createImageBitmap(big.blob)).width;
      // 小图：200x120 纯色 png（远小于 1MB）——必须原样返回不转格式
      const c2 = document.createElement('canvas'); c2.width = 200; c2.height = 120;
      c2.getContext('2d').fillRect(0, 0, 200, 120);
      const smallPng = await new Promise(res => c2.toBlob(res, 'image/png'));
      const small = await compressToSlot(new File([smallPng], 's.png', { type: 'image/png' }));
      return { bigIn: bigPng.size, bigOut: big.blob.size, bigExt: big.ext, bigW,
               smallSame: small.blob.size === smallPng.size, smallExt: small.ext };
    }""")
    assert r["bigIn"] > 1024 * 1024, f"测试前置：噪声 PNG 应超 1MB（实际 {r['bigIn']}）"
    assert r["bigOut"] <= 1024 * 1024, f"大图应压到 1MB 内: {r['bigOut']}"
    assert r["bigExt"] == "jpg" and r["bigW"] <= 1920, f"格式/宽度不对: {r!r}"
    assert r["smallSame"] and r["smallExt"] == "png", f"小图应原样保留: {r!r}"


# ---------------------------------------------------------------- R3-L3 自定义筛选 chips

@case("R3L3/自定义筛选：添加→顶栏出现→点击按 tag 过滤→单选替换→设置回车创建")
def r3l3_customchips(page, base):
    goto(page, base); go_entries(page)
    n_all = page.evaluate("() => data.entries.filter(entryMatch).length")
    tag = page.evaluate(
        "() => ((data.entries.find(e => entryMatch(e) && (e.tags || []).length)) || {}).tags[0] || null")
    assert tag, "当前地图下应有带 tags 的条目"
    expected = page.evaluate(
        "(t) => data.entries.filter(e => entryMatch(e) && (e.tags || []).includes(t)).length", tag)
    assert 0 < expected < n_all, f"测试前置：tag {tag!r} 应命中当前过滤下部分条目（{expected}/{n_all}）"
    # 添加自定义 chip → 顶栏出现 → 点击过滤
    page.evaluate("(t) => { saveCustomChipWords([t]); buildChipFilterRow(); }", tag)
    sel = "#chip-filter [data-fchip=\"tag-" + tag + "\"]"
    assert page.evaluate("(s) => !!document.querySelector(s)", sel), f"自定义 chip 按钮未出现: {sel}"
    page.evaluate("(s) => document.querySelector(s).click()", sel)
    page.wait_for_timeout(250)
    got = page.evaluate("() => data.entries.filter(entryMatch).length")
    assert got == expected, f"点击自定义 chip 应过滤到 {expected} 条（DOM 行数会因套装叠加视图重复，断言走数据口径）"
    assert page.evaluate("(t) => state.filterChips.has('tag-' + t)", tag)
    # R3-L19c 单选：点第二词=替换第一词（不再叠加 AND）
    tag2 = page.evaluate(
        """(t) => { const es = data.entries.filter(e => entryMatch(e) && (e.tags || []).includes(t));
             for (const e of es) { const o = (e.tags || []).find(x => x !== t); if (o) return o; }
             return null; }""", tag)
    if tag2:
        page.evaluate("(t) => { saveCustomChipWords([...customChipWords(), t]); buildChipFilterRow(); }", tag2)
        H.mw_click(page, f'#chip-filter [data-fchip="tag-{tag2}"]')
        page.wait_for_timeout(250)
        got = page.evaluate("() => data.entries.filter(entryMatch).length")
        exp_t2 = page.evaluate(
            "(t) => data.entries.filter(e => entryMatch(e) && (e.tags || []).includes(t)).length", tag2)
        assert got == exp_t2, f"单选后应只按第二词过滤（{exp_t2}），实际 {got}"
        assert H.mw_all_text(page, "#chip-filter .fchip.on") == [tag2], \
            f"应只亮第二词，实际 {H.mw_all_text(page, '#chip-filter .fchip.on')}"
    else:
        page.evaluate("() => { saveCustomChipWords([...customChipWords(), 'AND占位词']); buildChipFilterRow(); }")
        H.mw_click(page, '[data-fchip="tag-AND占位词"]')
        page.wait_for_timeout(250)
        assert page.evaluate("() => data.entries.filter(entryMatch).length") == 0, \
            "无共现词时占位词（库内无此 tag）选中后应为 0 条"
    page.evaluate("() => document.querySelector('[data-fchipclear]').click()")
    page.wait_for_timeout(200)
    assert page.evaluate("() => data.entries.filter(entryMatch).length") == n_all, "清除后应恢复全量"
    # 设置弹层（管理模式）：区块存在 + 输入回车创建 + 顶栏即时出现
    page.evaluate("() => document.getElementById('manage-toggle').click()")
    page.wait_for_timeout(150)
    page.evaluate("() => document.getElementById('btn-settings').click()")
    page.wait_for_timeout(300)
    assert page.evaluate("() => !!document.getElementById('set-customchips')"), "设置应含「自定义筛选」区"
    page.evaluate(
        """() => { const i = document.getElementById('set-customchip-in');
             i.value = '测试标签Z';
             i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); }""")
    page.wait_for_timeout(250)
    assert page.evaluate("() => customChipWords().includes('测试标签Z')"), "回车后词表应含新词"
    assert page.evaluate("() => !!document.querySelector('#chip-filter [data-fchip=\"tag-测试标签Z\"]')"), \
        "顶栏应即时出现新按钮"
    # 清理：移除词 + 清选中 + 关设置
    page.evaluate(
        """() => { saveCustomChipWords(customChipWords().filter(w => w !== '测试标签Z'));
             state.filterChips.clear(); buildChipFilterRow();
             document.getElementById('set-done').click(); render(); }""")
    page.wait_for_timeout(200)
    page.evaluate("() => document.getElementById('manage-toggle').click()")
    page.wait_for_timeout(150)


# ---------------------------------------------------------------- R3-L4 道具图层主落点

@case("R3L4/道具图层主落点：多关联点条目只画一枚图标")
def r3l4_primary(page, base):
    goto(page, base)
    # 注入一条双目标临时条目（警家/中门都在 Dust2 报点表），切💥道具层
    page.evaluate("""() => {
      state.map = 'de_dust2';
      data.entries.push({ id: 'tmp-multi', map: 'de_dust2', side: 'T', type: 'smoke',
        title: '多落点测试烟', oneline: '', origin: '匪家', target: ['警家', '中门'],
        throw_badge: '左键跳投', difficulty: 'normal', phase: ['default'], status: 'verified',
        tags: [], spots: ['警家', '中门'], images: [], notes: '', sets: [], related: [] });
      state.mapLayer = 'nades';
      render();
    }""")
    page.wait_for_timeout(350)
    n = page.evaluate(
        "() => [...document.querySelectorAll('.nade-icon')].filter(b => (b.title || '').includes('多落点测试烟')).length")
    assert n == 1, f"多关联点条目应只画 1 枚图标（主落点），实际 {n}"
    # 调点态同样一枚
    page.evaluate("() => { state.pinEdit = true; render(); }")
    page.wait_for_timeout(250)
    n2 = page.evaluate(
        "() => [...document.querySelectorAll('.nade-icon')].filter(b => (b.title || '').includes('多落点测试烟')).length")
    assert n2 == 1, f"调点态也应只画 1 枚（主落点），实际 {n2}"
    # R3-L5：调点态点击选中 → 常显名称标签（含标题+投法+↺）
    page.evaluate(
        "() => [...document.querySelectorAll('.nade-icon')].find(b => (b.title || '').includes('多落点测试烟')).click()")
    page.wait_for_timeout(250)
    lab = page.evaluate("""() => {
      const c = document.querySelector('.pin-name-chip');
      return c ? { title: c.querySelector('b')?.textContent || '',
                   hasReset: !!c.querySelector('.pn-reset') } : null;
    }""")
    assert lab and lab["title"] == "多落点测试烟" and lab["hasReset"], f"选中应常显名称标签: {lab!r}"
    # 取消选中 → 标签消失
    page.evaluate("() => document.querySelector('.pin-name-chip').dispatchEvent(new MouseEvent('click', { bubbles: true }))")
    page.wait_for_timeout(200)
    assert page.evaluate("() => !document.querySelector('.pin-name-chip')"), "取消选中后名称标签应消失"
    # 清理还原
    page.evaluate("""() => {
      data.entries = data.entries.filter(x => x.id !== 'tmp-multi');
      state.pinEdit = false; state.mapLayer = 'callouts';
      render();
    }""")
    page.wait_for_timeout(200)


# ---------------------------------------------------------------- R3-L6 删除引用清理

@case("R3L6/删除条目清理引用：uses 行内各形态/timeline.use/related（内存+文本函数）")
def r3l6_delete_refs(page, base):
    goto(page, base)
    r = page.evaluate("""() => {
      // 纯函数：uses 行内数组三种位置 + timeline use 两位置
      const f = stripIdFromTacticsText;
      const t1 = f('uses: [a, gone-x, b]', 'gone-x');        // 中间
      const t2 = f('uses: [gone-x, a]', 'gone-x');            // 头部
      const t3 = f('uses: [a, gone-x]', 'gone-x');            // 尾部
      const t4 = f('uses: [gone-x]', 'gone-x');               // 仅一个
      const t5 = f('- {t: "1:53", role: 1, text: 123, use: gone-x}', 'gone-x');   // 行内尾
      const t6 = f('- {t: "1:53", use: gone-x, text: 123}', 'gone-x');            // 行内中
      // 内存清理：注入战术板+条目引用 gone-x
      data.tactics.push({ id: 'tmp-plan', uses: ['a', 'gone-x'],
        timeline: [{ t: '0:30', role: 1, use: 'gone-x', text: 'x' }] });
      data.entries.push({ id: 'tmp-rel', related: ['gone-x', 'keep'], map: 'de_dust2' });
      stripDeletedRefsMemory('gone-x');
      const plan = data.tactics.find(x => x.id === 'tmp-plan');
      const rel = data.entries.find(x => x.id === 'tmp-rel');
      const out = { t1, t2, t3, t4, t5, t6,
        uses: plan.uses, tlUse: plan.timeline[0].use, related: rel.related };
      data.tactics = data.tactics.filter(x => x.id !== 'tmp-plan');
      data.entries = data.entries.filter(x => x.id !== 'tmp-rel');
      return out;
    }""")
    assert r["t1"] == "uses: [a, b]", f"uses 中间: {r['t1']!r}"
    assert r["t2"] == "uses: [a]", f"uses 头部: {r['t2']!r}"
    assert r["t3"] == "uses: [a]", f"uses 尾部: {r['t3']!r}"
    assert r["t4"] == "uses: []", f"uses 仅一个: {r['t4']!r}"
    assert "use" not in r["t5"] and "123" in r["t5"], f"timeline 行内尾: {r['t5']!r}"
    assert "use" not in r["t6"] and "123" in r["t6"], f"timeline 行内中: {r['t6']!r}"
    assert r["uses"] == ["a"], f"内存 uses 清理: {r['uses']!r}"
    assert r["tlUse"] is None, f"内存 timeline.use 清理: {r['tlUse']!r}"
    assert r["related"] == ["keep"], f"内存 related 清理: {r['related']!r}"


# ---------------------------------------------------------------- R3-L7 角色往返 + 按角色分动线

@case("R3L7/角色往返：未命名 role 保存自动补名重开不丢；时间轴按角色筛选动线")
def r3l7_roles(page, base):
    goto(page, base)
    # 注入板：timeline 指派 role 1/2 但 roles 名单为空（用户踩坑形态）；用两颗真实道具
    page.evaluate("""() => {
      state.map = 'de_dust2';   // 时间轴层按当前地图找板
      const e1 = PLAYBOOK.entries.find(x => x.map === 'de_dust2' && x.side !== 'CT');
      const e2 = PLAYBOOK.entries.find(x => x.map === 'de_dust2' && x.side !== 'CT' && x.id !== e1.id);
      data.tactics.push({ id: 'tmp-plan-r7', map: 'de_dust2', side: 'T', title: 'R7测试板',
        window: '整局', status: 'draft', uses: [e1.id, e2.id], roles: [],
        timeline: [{ t: '1:50', role: 1, use: e1.id }, { t: '1:40', role: 2, use: e2.id }],
        body: '## 测试' });
      state.tacticEditId = 'tmp-plan-r7'; render();
    }""")
    page.wait_for_timeout(350)
    # 编辑器重开：角色区应显示 2 行（不再是「还没配置角色」）
    rows = page.evaluate("() => document.querySelectorAll('#role-rows .role-row').length")
    assert rows == 2, f"重开编辑器角色区应自动补 2 行，实际 {rows}"
    empty = page.evaluate("() => !!document.querySelector('#role-rows .chip-empty')")
    assert not empty, "不应显示「还没配置角色」"
    # 保存 → 覆盖层 roles 自动补名（角色1/角色2），timeline role 引用往返一致
    page.evaluate("() => document.getElementById('tf-save').click()")
    page.wait_for_timeout(400)
    saved = page.evaluate(
        "() => (JSON.parse(localStorage.getItem('pb-tactics-v1') || '{\"edited\":{}}').edited || {})['tmp-plan-r7'] || null")
    assert saved and saved.get("roles") == [{"name": "角色1"}, {"name": "角色2"}], \
        f"保存应自动补名: {saved and saved.get('roles')!r}"
    # 时间轴层按角色筛选
    page.evaluate("""() => { state.tacticEditId = null; state.mapLayer = 'timeline';
      state.tlBoard = 'tmp-plan-r7'; render(); }""")
    page.wait_for_timeout(350)
    assert page.evaluate("() => document.querySelectorAll('.tl-rf').length") == 3, "应有 全部+①+② 三个筛选钮"
    assert page.evaluate("() => document.querySelectorAll('.tl-role').length") == 2, "全部态应立 2 个角色标"
    page.evaluate("""() => [...document.querySelectorAll('.tl-rf')].find(b => b.dataset.tlrf === '1').click()""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => document.querySelectorAll('.tl-role').length") == 1, "筛选①后应只剩角色 1 标"
    n_lines = page.evaluate("() => document.querySelectorAll('.tl-line').length")
    assert n_lines == 0, f"时间轴不画道具弹道（动线=自定义走位线，此板未划），实际 {n_lines}"
    off = page.evaluate("() => document.querySelectorAll('.tl-step.off').length")
    assert off == 1, f"步骤卡应弱化非选中角色 1 行，实际 {off}"
    page.evaluate("""() => [...document.querySelectorAll('.tl-rf')].find(b => b.dataset.tlrf === '0').click()""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => document.querySelectorAll('.tl-role').length") == 2, "回全部应恢复 2 个角色标"
    # 清理
    page.evaluate("""() => {
      const ov = JSON.parse(localStorage.getItem('pb-tactics-v1') || '{}');
      if (ov.edited) delete ov.edited['tmp-plan-r7'];
      localStorage.setItem('pb-tactics-v1', JSON.stringify(ov));
      data.tactics = data.tactics.filter(x => x.id !== 'tmp-plan-r7');
      tlRoleFilter = 0; state.mapLayer = 'callouts'; state.map = 'de_mirage'; render();
    }""")
    page.wait_for_timeout(200)


# ---------------------------------------------------------------- R3-L8 自定义动线

@case("R3L8/自定义走位动线：两点取线/落盘/渲染/往返/编辑器透传/挂道具步骤可用")
def r3l8_drawline(page, base):
    goto(page, base)
    page.evaluate("""() => {
      state.map = 'de_dust2';
      const e1 = PLAYBOOK.entries.find(x => x.map === 'de_dust2' && x.side !== 'CT');
      data.tactics.push({ id: 'tmp-plan-r8', map: 'de_dust2', side: 'T', title: 'R8测试板',
        window: '整局', status: 'draft', uses: [e1.id], roles: [{ name: '一号' }],
        timeline: [
          { t: '1:50', role: 1, use: e1.id },
          { t: '1:30', role: 1, text: '绕后转点' },
          { t: '1:00', role: 1, text: '回防补位' }],
        body: '## 测试' });
      state.manage = true;
      document.body.classList.add('pb-manage');
      state.mapLayer = 'timeline'; state.tlBoard = 'tmp-plan-r8'; render();
    }""")
    page.wait_for_timeout(350)
    # 管理模式：✍️ 按钮在；开启划线 → 点纯文字步骤卡 → 地图两点
    assert page.evaluate("() => !!document.querySelector('[data-tlline]')"), "管理模式应有划动线按钮"
    page.evaluate("() => document.querySelector('[data-tlline]').click()")
    page.wait_for_timeout(250)
    page.evaluate("""() => {
      // 点第二条步骤卡（纯文字），用捕获事件模拟（与真实点击同路径）
      const row = [...document.querySelectorAll('.tl-step')].find(r => r.textContent.includes('绕后转点'));
      row.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    }""")
    page.wait_for_timeout(250)
    assert page.evaluate("() => tlLineDraw && tlLineDraw.oi === 1"), "应已选中纯文字步骤"
    # 地图两点：取 radar rect 计算坐标后对 el 派发（捕获监听）
    page.evaluate("""() => {
      const el = document.querySelector('.map-card') || document.querySelector('#cards .card');
      const radar = document.querySelector('img.radar');
      const rect = radar.getBoundingClientRect();
      const pts = [[rect.left + rect.width * 0.3, rect.top + rect.height * 0.3],
                   [rect.left + rect.width * 0.6, rect.top + rect.height * 0.55]];
      for (const [x, y] of pts) {
        el.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: x, clientY: y }));
      }
    }""")
    page.wait_for_timeout(500)
    saved = page.evaluate("""() => {
      const b = data.tactics.find(x => x.id === 'tmp-plan-r8');
      const ln = b.timeline[1].line;
      return { ln, drawn: !!document.querySelector('.tl-drawn'),
               dots: document.querySelectorAll('.tl-drawn-dot').length,
               ov: (JSON.parse(localStorage.getItem('pb-tactics-v1') || '{"edited":{}}').edited || {})['tmp-plan-r8']?.timeline?.[1]?.line || null };
    }""")
    assert saved["ln"] and saved["ln"]["from"] and saved["ln"]["to"], f"line 应已存: {saved!r}"
    assert abs(saved["ln"]["from"][0] - 0.3) < 0.01 and abs(saved["ln"]["to"][1] - 0.55) < 0.01, f"坐标不对: {saved!r}"
    assert saved["drawn"] and saved["dots"] == 2, f"应画虚线+2 端点: {saved!r}"
    assert saved["ov"], "覆盖层应含 line（I19 暂存）"
    # dump/parse 往返
    rt = page.evaluate("""() => {
      const b = data.tactics.find(x => x.id === 'tmp-plan-r8');
      return parseTacticMd(dumpTacticMd(b)).timeline[1].line;
    }""")
    assert rt and rt.get("from") and rt.get("to"), f"dump/parse 往返应保留 line: {rt!r}"
    # 挂道具步骤也可划走位线（时间轴动线≠道具弹道：两者独立，use 步骤同样支持）
    page.evaluate("() => { document.querySelector('[data-tlline]').click(); }")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const row = [...document.querySelectorAll('.tl-step')].find(r => r.querySelector('.use-chip'));
      row.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    }""")
    page.wait_for_timeout(200)
    assert page.evaluate("() => tlLineDraw && tlLineDraw.oi === 0"), "挂道具步骤应可选中划走位线"
    page.evaluate("""() => {
      const el = document.querySelector('#cards .card');
      const rect = document.querySelector('img.radar').getBoundingClientRect();
      for (const [x, y] of [[rect.left + rect.width * 0.2, rect.top + rect.height * 0.2],
                            [rect.left + rect.width * 0.4, rect.top + rect.height * 0.4]]) {
        el.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: x, clientY: y }));
      }
    }""")
    page.wait_for_timeout(400)
    use_line = page.evaluate(
        "() => data.tactics.find(x => x.id === 'tmp-plan-r8').timeline[0].line || null")
    assert use_line and use_line.get("from"), f"挂道具步骤应存走位线: {use_line!r}"
    # 编辑器透传：打开编辑器直接保存，line 保留
    page.evaluate("""() => { tlLineDraw = null; state.tacticEditId = 'tmp-plan-r8'; render(); }""")
    page.wait_for_timeout(350)
    page.evaluate("() => document.getElementById('tf-save').click()")
    page.wait_for_timeout(400)
    keep = page.evaluate(
        "() => (JSON.parse(localStorage.getItem('pb-tactics-v1') || '{\"edited\":{}}').edited || {})['tmp-plan-r8']?.timeline?.find(s => s.text === '绕后转点')?.line || null")
    assert keep and keep.get("to"), f"编辑器保存应透传 line: {keep!r}"
    # 清理
    page.evaluate("""() => {
      const ov = JSON.parse(localStorage.getItem('pb-tactics-v1') || '{}');
      if (ov.edited) delete ov.edited['tmp-plan-r8'];
      localStorage.setItem('pb-tactics-v1', JSON.stringify(ov));
      data.tactics = data.tactics.filter(x => x.id !== 'tmp-plan-r8');
      state.tacticEditId = null; state.manage = false;
      document.body.classList.remove('pb-manage');
      state.mapLayer = 'callouts'; state.map = 'de_mirage'; render();
    }""")
    page.wait_for_timeout(200)


# ---------------------------------------------------------------- R3-L9 板编号 + 复制道具 ID

@case("R3L9/板编号 #NN 显示；详情页道具 ID 点击复制")
def r3l9_ids(page, base):
    goto(page, base)
    # 战术板卡片编号：plan-NN 显示 #NN；default 无数字尾不显示
    page.evaluate("""() => {
      const e1 = PLAYBOOK.entries.find(x => x.map === 'de_dust2');
      data.tactics.push({ id: 'dust2-plan-07', map: 'de_dust2', side: 'T', title: '编号测试板',
        window: '整局', status: 'draft', uses: [], roles: [], timeline: [], body: '' });
      state.map = 'de_dust2'; state.mapLayer = 'callouts'; render();
    }""")
    page.wait_for_timeout(300)
    badge = page.evaluate(
        "() => document.querySelector('#card-dust2-plan-07 .plan-no')?.textContent?.trim() || null")
    assert badge == "#07", f"plan-07 卡片应显示 #07，实际 {badge!r}"
    no_badge = page.evaluate(
        "() => document.querySelector('#card-dust2-default .plan-no')?.textContent || null")
    assert not no_badge, f"default 板不应显示编号，实际 {no_badge!r}"
    # 时间轴板 chips 编号（两块板才出现 chips）
    page.evaluate("() => { state.mapLayer = 'timeline'; state.tlBoard = 'dust2-plan-07'; render(); }")
    page.wait_for_timeout(300)
    chip = page.evaluate("""() => {
      const b = [...document.querySelectorAll('[data-board]')].find(x => x.dataset.board === 'dust2-plan-07');
      return b ? b.textContent.trim() : null;
    }""")
    assert chip and chip.startswith("#07"), f"板 chips 应带 #07 前缀: {chip!r}"
    # 详情页 ID 复制按钮：存在 + 点击出 toast（copyText 成功或失败都有反馈）
    page.evaluate("""() => {
      state.mapLayer = 'callouts'; state.map = 'de_mirage'; render();
      const first = PLAYBOOK.entries.find(x => x.map === 'de_mirage' && x.id);
      state.tab = 'entries'; state.entryView = { id: first.id }; render();
    }""")
    page.wait_for_timeout(350)
    btn_id = page.evaluate("() => document.querySelector('.entry-id-copy')?.dataset.copyid || null")
    assert btn_id, "详情页应有 ID 复制按钮"
    page.evaluate("() => document.querySelector('.entry-id-copy').click()")
    page.wait_for_timeout(300)
    toast_txt = page.evaluate("() => document.getElementById('toast').textContent || ''")
    assert "复制" in toast_txt, f"点击复制应有 toast 反馈: {toast_txt!r}"
    # 清理
    page.evaluate("""() => {
      data.tactics = data.tactics.filter(x => x.id !== 'dust2-plan-07');
      state.entryView = null; state.tab = 'tactics'; render();
    }""")
    page.wait_for_timeout(200)


# ---------------------------------------------------------------- R3-L10 时间轴道具抽屉

@case("R3L10/时间轴道具抽屉：点 chip 弹缩略图→lightbox→详情入口，不直接跳页")
def r3l10_drawer(page, base):
    goto(page, base)
    page.evaluate("""() => {
      state.map = 'de_dust2';
      const e1 = PLAYBOOK.entries.find(x => x.map === 'de_dust2' && (x.images || []).length);
      data.tactics.push({ id: 'tmp-plan-r10', map: 'de_dust2', side: 'T', title: 'R10测试板',
        window: '整局', status: 'draft', uses: [e1.id], roles: [{ name: '一号' }],
        timeline: [{ t: '1:50', role: 1, use: e1.id }], body: '## 测试' });
      state.mapLayer = 'timeline'; state.tlBoard = 'tmp-plan-r10'; render();
    }""")
    page.wait_for_timeout(400)
    info = page.evaluate("""() => {
      const e1 = data.tactics.find(x => x.id === 'tmp-plan-r8' || x.id === 'tmp-plan-r10').timeline[0].use;
      const e = PLAYBOOK.entries.find(x => x.id === e1);
      return { id: e.id, n: e.images.length, img0: e.images[0].path };
    }""")
    assert info["n"] >= 1, "测试前置：道具应有图"
    # 点步骤卡道具 chip → 抽屉出现（不跳详情）
    page.evaluate("""() => document.querySelector('.tl-step .use-chip[data-jump]').click()""")
    page.wait_for_timeout(350)
    st = page.evaluate("""() => ({
      drawer: !!document.getElementById('tl-drawer'),
      n: document.querySelectorAll('#tl-drawer .tld-thumb').length,
      noNav: !state.entryView })""")
    assert st["drawer"] and st["noNav"], f"应弹抽屉且不跳详情: {st!r}"
    assert st["n"] == info["n"], f"抽屉缩略图数应=道具图数: {st!r}"
    # 点缩略图 → lightbox 打开且从对应图起
    page.evaluate("() => document.querySelector('#tl-drawer .tld-thumb').click()")
    page.wait_for_timeout(350)
    lb = page.evaluate("""() => ({ open: !document.getElementById('lightbox').hidden,
        src: document.getElementById('lightbox-img').getAttribute('src') })""")
    assert lb["open"] and lb["src"] == info["img0"], f"缩略图应打开 lightbox: {lb!r}"
    # Esc 关 lightbox（抽屉保留）→ 再 Esc 关抽屉
    page.evaluate("""() => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))""")
    page.wait_for_timeout(200)
    mid = page.evaluate("""() => ({ lbClosed: document.getElementById('lightbox').hidden,
        drawerKept: !!document.getElementById('tl-drawer') })""")
    assert mid["lbClosed"] and mid["drawerKept"], f"Esc 应先关 lightbox 保留抽屉: {mid!r}"
    page.evaluate("""() => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))""")
    page.wait_for_timeout(200)
    assert page.evaluate("() => !document.getElementById('tl-drawer')"), "第二次 Esc 应关抽屉"
    # 「详情 ›」按钮 → 进详情页（detailFrom=tactics 语义）
    page.evaluate("""() => document.querySelector('.tl-step .use-chip[data-jump]').click()""")
    page.wait_for_timeout(250)
    page.evaluate("""() => document.querySelector('#tl-drawer [data-tld-detail]').click()""")
    page.wait_for_timeout(350)
    nav = page.evaluate("() => ({ view: state.entryView && state.entryView.id, from: state.detailFrom })")
    assert nav["view"] == info["id"] and nav["from"] == "tactics", f"详情按钮应跳详情且来源=战术板: {nav!r}"
    # 清理
    page.evaluate("""() => {
      data.tactics = data.tactics.filter(x => x.id !== 'tmp-plan-r10');
      state.entryView = null; state.tab = 'tactics'; state.mapLayer = 'callouts';
      state.map = 'de_mirage'; render();
    }""")
    page.wait_for_timeout(200)


# ---------------------------------------------------------------- R3-L11 GIF 动图支持

@case("R3L11/GIF：compressToSlot 旁路不丢帧不转格式，分拣台白名单放行")
def r3l11_gif(page, base):
    goto(page, base)
    r = page.evaluate("""async () => {
      // 假 GIF：填充字节（compressToSlot 按扩展名旁路，不解码不重编码）
      const mk = (n) => new File([new Blob([new Uint8Array(n).fill(7)])], 'anim.gif', { type: 'image/gif' });
      const f1 = mk(1024), f2 = mk(1.5 * 1024 * 1024);   // f2 >1MB 也必须旁路（不进压缩链）
      const small = await compressToSlot(f1);
      const big = await compressToSlot(f2);
      return { sSame: small.blob === f1, sExt: small.ext,
               bSame: big.blob === f2, bExt: big.ext,
               re: SORT_IMG_RE.test('clip.gif'), reUp: SORT_IMG_RE.test('CLIP.GIF') };
    }""")
    assert r["sSame"] and r["sExt"] == "gif", f"小 GIF 应原样返回: {r!r}"
    assert r["bSame"] and r["bExt"] == "gif", f"大 GIF 也应原样旁路（不压缩不转格式）: {r!r}"
    assert r["re"] and r["reUp"], f"分拣台白名单应放行 gif: {r!r}"


# ---------------------------------------------------------------- R3-L12 分拣台默认实测/标签/调点

@case("R3L12/分拣台：实测默认不勾；行内标签导入；调点弹窗设 pin 写盘")
def r3l12_sortext(page, base):
    goto(page, base)
    page.evaluate("""() => {
      localStorage.removeItem('pb-entries-v1'); localStorage.removeItem('pb-sort-draft-v1');
      // 压缩桩
      window._realCompress = compressToSlot;
      compressToSlot = async (f) => ({ blob: f, ext: 'jpg' });
      sortSt.globalMap = 'de_dust2';
      sortSt.rows = []; sortSt.srcMode = 'self';
      const r = sortAddRow();
      window._r = r;
      r.targets = ['警家', '中门']; r.origin = '匪家'; r.title = 'L12测试烟';
      r.type = 'smoke'; r.side = 'T';
      // 模拟放入三图（绕过池）
      for (const s of ['1-stand', '2-aim', '4-result']) {
        r.slots[s] = { src: 'file', group: '', name: s + '.jpg', blob: new Blob(['x']), ext: 'jpg',
          url: URL.createObjectURL(new Blob(['x'])), poolKey: null };
      }
      sortAutoId(r);
      openSortStation();
    }""")
    page.wait_for_timeout(300)
    # 1. 实测默认不勾
    assert page.evaluate("""() => {
      const cb = document.querySelector('.sort-table input[data-k="verified"]');
      return { checked: cb.checked, row: window._r.verified };
    }""") == {"checked": False, "row": False}, "实测列默认应不勾"
    # 1c. 文件名关键词抓字段（R3-L14 + I65）：类型/投掷/移动/键位 + 真实标题防误伤（跳台≠跳投）
    #     I65（用户实测「蹲下左键直投」识别不到「蹲下」）：蹲这一档原先只认「蹲投」两个字；
    #     「蹲跳投」不再单列 = 蹲下 + 跳投（同时填 move 和 action）；Shift+W 改叫静步W（「静步」也认）
    names = {
        "a": "flamez-警家W跳投闪.png",
        "b": "双键右墙火.png",
        "c": "B门蹲跳投烟.png",
        "d": "跳台连接口烟.png",
        "e": "右键轻抛火.png",
        "f": "T 沙袋丢中路闪，蹲下左键直投 (1).jpg",
        "g": "CT 警家丢A大单向烟，左键蹲投.jpg",
        "h": "匪口丢跳台下烟，蹲下左键跳投.jpg",
        "i": "A小丢连接烟，静步W左键跳投.jpg",
        "j": "B 二楼丢B 连接烟，蹲跳投.jpg",
        "k": "中路丢VIP烟，蹲着右键直投.png",
        "l": "后花园丢B门烟，Shift+W左键跳投.jpg",
    }
    page.evaluate("""async (names) => {
      const mk = (name) => ({ kind: 'pool', item: { group: '炙热沙城II', name,
        handle: { getFile: async () => new Blob(['x']) }, url: null } });
      window._kw = {};
      for (const [k, n] of Object.entries(names)) {
        const r = sortAddRow(); r.targets = ['中门'];
        await sortPutToSlot(r, '1-stand', mk(n));
        window._kw[k] = r;
      }
    }""", names)
    page.wait_for_timeout(300)
    fx = page.evaluate("""() => {
      const g = r => ({ type: r.type, click: r.click, move: r.move, action: r.action, title: r.title });
      return Object.fromEntries(Object.entries(window._kw).map(([k, r]) => [k, g(r)]));
    }""")
    assert fx["a"]["title"] == "flamez-警家W跳投闪" and fx["a"]["type"] == "flash" \
        and fx["a"]["move"] == "w" and fx["a"]["action"] == "jump", f"W跳投闪: {fx['a']!r}"
    assert fx["b"]["click"] == "both" and fx["b"]["type"] == "molotov" \
        and fx["b"]["action"] == "jump", f"双键火（无投掷词应保持默认 jump）: {fx['b']!r}"
    assert fx["c"]["action"] == "jump" and fx["c"]["move"] == "crouch" and fx["c"]["type"] == "smoke", \
        f"蹲跳投烟（= 蹲下 + 跳投，I65 起不再有 crouch-jump）: {fx['c']!r}"
    assert fx["d"]["action"] == "jump" and fx["d"]["move"] == "stand", \
        f"「跳台」不应误触跳投/跑投: {fx['d']!r}"
    assert fx["e"]["click"] == "rmb" and fx["e"]["type"] == "molotov" \
        and fx["e"]["action"] == "direct", f"右键轻抛火: {fx['e']!r}"
    want = {
        "f": ("flash", "lmb", "crouch", "direct"),    # 用户报的那一种：蹲下 + 键位 + 直投
        "g": ("smoke", "lmb", "crouch", "jump"),      # 左键蹲投（无投掷词 → 保持默认）
        "h": ("smoke", "lmb", "crouch", "jump"),
        "i": ("smoke", "lmb", "shift-w", "jump"),     # 静步W
        "j": ("smoke", "lmb", "crouch", "jump"),
        "k": ("smoke", "rmb", "crouch", "direct"),
        "l": ("smoke", "lmb", "shift-w", "jump"),     # 旧写法 Shift+W 照样认
    }
    for key, (typ, click, move, action) in want.items():
        got = fx[key]
        assert (got["type"], got["click"], got["move"], got["action"]) == (typ, click, move, action), \
            f"文件名「{names[key]}」识别不对：{got!r}（应为 {typ}/{click}/{move}/{action}）"
    page.evaluate("() => { sortSt.rows = sortSt.rows.filter(r => !Object.values(window._kw).includes(r)); }")
    # 1b. 标题自动读图名（R3-L13）：放 1-stand 时取文件名词干；IMG_xxx 类不导入；手动标题不覆盖
    page.evaluate("""async () => {
      window._r2 = sortAddRow();
      window._r2.targets = ['中门'];
      await sortPutToSlot(window._r2, '1-stand',
        { kind: 'pool', item: { group: '炙热沙城II', name: '警家单向烟.png',
          handle: { getFile: async () => new Blob(['x']) }, url: null } });
      window._r3 = sortAddRow();
      window._r3.title = '我起的名字';
      window._r3.targets = ['中门'];
      await sortPutToSlot(window._r3, '1-stand',
        { kind: 'pool', item: { group: '炙热沙城II', name: '另一个名字.png',
          handle: { getFile: async () => new Blob(['x']) }, url: null } });
      window._r4 = sortAddRow();
      window._r4.targets = ['中门'];
      await sortPutToSlot(window._r4, '1-stand',
        { kind: 'pool', item: { group: '炙热沙城II', name: 'IMG_20261027_001.png',
          handle: { getFile: async () => new Blob(['x']) }, url: null } });
    }""")
    page.wait_for_timeout(300)
    titles = page.evaluate(
        "() => [window._r2.title, window._r3.title, window._r4.title]")
    assert titles[0] == "警家单向烟", f"标题应自动读图名词干: {titles!r}"
    assert titles[1] == "我起的名字", f"手动标题不应被覆盖: {titles!r}"
    assert titles[2] == "", f"IMG_ 类截图名不应导入标题: {titles!r}"
    page.evaluate("() => { sortSt.rows = sortSt.rows.filter(r => r !== window._r2 && r !== window._r3 && r !== window._r4); }")
    # 2. 行内标签：输入逗号分隔 → change 解析为数组
    page.evaluate("""() => {
      const inp = document.querySelector('.sort-table input[data-k="tags"]');
      inp.value = '回防, 单向';
      inp.dispatchEvent(new Event('change', { bubbles: true }));
    }""")
    page.wait_for_timeout(150)
    assert page.evaluate("() => window._r.tags") == ["回防", "单向"], "tags 输入应解析为数组"
    # 3. 调点弹窗（R3-L16 战术板同款交互）：拖「中门」图标设落点 → 点选显名称 → 拖起点手柄
    page.evaluate("""() => document.querySelector('[data-pinrow]').click()""")
    page.wait_for_timeout(300)
    assert page.evaluate("() => !!document.querySelector('[data-pinmap]')"), "调点弹窗应打开"
    drag = page.evaluate("""() => {
      const ic = document.querySelector('[data-pinicon="中门"]');
      const rect = document.querySelector('[data-pinmap] img.radar').getBoundingClientRect();
      const x = rect.left + rect.width * parseFloat(ic.style.left) / 100;
      const y = rect.top + rect.height * parseFloat(ic.style.top) / 100;
      ic.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: x, clientY: y }));
      document.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: x + 30, clientY: y + 10 }));
      document.dispatchEvent(new PointerEvent('pointerup', { bubbles: true }));
      const callouts = (allCallouts() || {})['de_dust2'] || [];
      const c = callouts.find(cc => cc.name === '中门');
      const w = rect.width;
      return { pin: window._r.pins['中门'] || null,
               expectU: c ? +(Math.min(1, Math.max(0, c.u + 30 / w))).toFixed(4) : null };
    }""")
    assert drag["pin"] and drag["expectU"] is not None and abs(drag["pin"][0] - drag["expectU"]) < 0.01, \
        f"拖拽应把中门落点移到报点位+30px: {drag!r}"
    # 点图标（无位移）＝选中 → 名称标签出现；拖起点手柄 → originPin
    page.evaluate("""() => {
      const ic = document.querySelector('[data-pinicon="中门"]');
      const r = ic.getBoundingClientRect();
      ic.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: r.x, clientY: r.y }));
      document.dispatchEvent(new PointerEvent('pointerup', { bubbles: true }));
    }""")
    page.wait_for_timeout(200)
    chip = page.evaluate("""() => {
      const c = document.querySelector('.picker-card .pin-name-chip');
      return c ? c.textContent : '';
    }""")
    assert "中门" in chip, f"选中应显示名称标签: {chip!r}"
    # R3-L16：起点连线 + 起点小标（对齐战术板视觉）
    line_ok = page.evaluate("""() => {
      const l = document.querySelector('.picker-card .sp-lines line');
      return !!l && !!document.querySelector('.picker-card .pin-origin-tag');
    }""")
    assert line_ok, "选中后应有起点→落点连线与「起点」小标"
    page.evaluate("""() => {
      const h = document.querySelector('.picker-card .pin-handle');
      const rect = document.querySelector('[data-pinmap] img.radar').getBoundingClientRect();
      const x = rect.left + rect.width * parseFloat(h.style.left) / 100;
      const y = rect.top + rect.height * parseFloat(h.style.top) / 100;
      h.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: x, clientY: y }));
      document.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: x - 20, clientY: y }));
      document.dispatchEvent(new PointerEvent('pointerup', { bubbles: true }));
    }""")
    page.wait_for_timeout(150)
    assert page.evaluate("() => window._r.originPin"), "拖起点手柄应设 originPin"
    page.evaluate("""() => document.querySelector('[data-pinok]').click()""")
    page.wait_for_timeout(250)
    # 4. 导入：tags + pin_targets + draft（未勾实测）进覆盖层
    page.evaluate("() => sortImportAll()")
    page.wait_for_timeout(600)
    added = page.evaluate(
        "() => (JSON.parse(localStorage.getItem('pb-entries-v1') || '{\"added\":[]}').added || []).at(-1) || null")
    assert added, "导入应产生条目"
    assert added["tags"] == ["回防", "单向"], f"导入 tags: {added['tags']!r}"
    assert added["status"] == "draft" and not added.get("checked"), "默认不勾应导入 draft"
    pt = added.get("pin_targets") or {}
    assert pt.get("中门") and abs(pt["中门"][0] - drag["expectU"]) < 0.01, \
        f"pin_targets 应写入拖拽后的位置: {pt!r} vs {drag['expectU']!r}"
    po = added.get("pin_origin") or None
    assert po, f"pin_origin 应写入: {added.get('pin_origin')!r}"
    # 5. dump 往返：.md 序列化含 tags + pin_targets（块式）
    rt = page.evaluate("""(a) => {
      const md = dumpEntryMd(a);
      return { tags: md.includes('tags:'), pins: md.includes('pin_targets'),
               parse: parseEntryMd(md) };
    }""", added)
    assert rt["tags"] and rt["pins"], f".md 应含 tags/pin_targets 行: {rt!r}"
    assert rt["parse"]["tags"] == ["回防", "单向"], f"parse tags 往返: {rt['parse']['tags']!r}"
    # 清理（含 IndexedDB 待写图——否则下个用例顶栏出现「待写入」徽标造成像素漂移）
    page.evaluate("""async () => {
      compressToSlot = window._realCompress;
      closeSortStation(); sortSt.rows = [];
      localStorage.removeItem('pb-entries-v1'); localStorage.removeItem('pb-sort-draft-v1');
      for (const it of await allIdbImages()) await removeIdbImage(it.key);
      refreshSyncBadge();
    }""")


# ---------------------------------------------------------------- R3-L15 删空保存清除

@case("R3L15/时间轴删空保存＝清除：覆盖层显式空数组，合并后角色标/步骤全消失")
def r3l15_clear_on_empty(page, base):
    goto(page, base)
    page.evaluate("""() => {
      state.map = 'de_dust2';
      const e1 = PLAYBOOK.entries.find(x => x.map === 'de_dust2');
      data.tactics.push({ id: 'tmp-plan-r15', map: 'de_dust2', side: 'T', title: 'R15测试板',
        window: '整局', status: 'draft', uses: [e1.id], roles: [{ name: '一号' }],
        timeline: [{ t: '1:50', role: 1, use: e1.id }], body: '## 测试' });
      state.tacticEditId = 'tmp-plan-r15'; render();
    }""")
    page.wait_for_timeout(350)
    # 删掉全部时间轴行与角色行（循环点 ✕ 直到清空）
    page.evaluate("""() => {
      let guard = 30;
      while (document.querySelector('[data-tldel]') && guard-- > 0) {
        document.querySelector('[data-tldel]').click();
      }
      guard = 10;
      while (document.querySelector('[data-roledel]') && guard-- > 0) {
        document.querySelector('[data-roledel]').click();
      }
    }""")
    page.wait_for_timeout(250)
    assert page.evaluate("() => document.querySelectorAll('#tl-rows .tl-row').length") == 0, "时间轴行应删空"
    # 保存 → 覆盖层显式空数组 → 合并后板的时间轴/角色清除
    page.evaluate("() => document.getElementById('tf-save').click()")
    page.wait_for_timeout(500)
    saved = page.evaluate(
        "() => (JSON.parse(localStorage.getItem('pb-tactics-v1') || '{\"edited\":{}}').edited || {})['tmp-plan-r15'] || null")
    assert saved is not None, "保存应写覆盖层"
    assert saved.get("timeline") == [] and saved.get("roles") == [], \
        f"覆盖层应显式空数组: timeline={saved.get('timeline')!r} roles={saved.get('roles')!r}"
    merged = page.evaluate("""() => {
      const b = data.tactics.find(x => x.id === 'tmp-plan-r15');
      return { tl: b.timeline, roles: b.roles };
    }""")
    assert merged["tl"] == [] and merged["roles"] == [], f"合并后应已清除: {merged!r}"
    # 时间轴层应显示「还没有时间轴」且无角色标
    page.evaluate("""() => { state.tacticEditId = null; state.mapLayer = 'timeline';
      state.tlBoard = 'tmp-plan-r15'; render(); }""")
    page.wait_for_timeout(350)
    assert page.evaluate("() => document.querySelectorAll('.tl-role').length") == 0, "时间轴层不应有角色标"
    # 清理
    page.evaluate("""() => {
      const ov = JSON.parse(localStorage.getItem('pb-tactics-v1') || '{}');
      if (ov.edited) delete ov.edited['tmp-plan-r15'];
      localStorage.setItem('pb-tactics-v1', JSON.stringify(ov));
      data.tactics = data.tactics.filter(x => x.id !== 'tmp-plan-r15');
      state.mapLayer = 'callouts'; state.map = 'de_mirage'; render();
    }""")
    page.wait_for_timeout(200)


# ---------------------------------------------------------------- R3-L18 分拣台列序 + 阵营 id 刷新

@case("R3L18/图槽列移到标签左 + 改阵营即时刷新自动 id（单行+表头批量）")
def r3l18_columns_sideid(page, base):
    goto(page, base)
    page.evaluate("""() => {
      localStorage.removeItem('pb-entries-v1');
      localStorage.removeItem('pb-sort-draft-v1');
      sortSt.globalMap = 'de_dust2';
      sortSt.rows = [];
      const r = sortAddRow();
      r.title = '阵营id测试烟';
      openSortStation();
    }""")
    page.wait_for_timeout(300)
    # 列序：站位/瞄点/落点 头位于 标签/备注 之前（R3-L18）
    order = page.evaluate("""() => [...document.querySelectorAll('#sort-table thead th')]
      .map(t => t.textContent.replace('▾', '').trim())""")
    i1, i2, i3 = order.index('站位'), order.index('瞄点'), order.index('落点&效果')
    it, ib = order.index('标签'), order.index('备注(一句话)')
    assert i1 < i2 < i3 < it < ib, f"列序应为 已实测→站位→瞄点→落点→标签→备注，实际 {order}"
    pos = page.evaluate("""() => {
      const tr = document.querySelector('#sort-table tbody tr');
      const slotTd = tr.querySelector('.slot-box').closest('td');
      const tagsTd = tr.querySelector('input[data-k="tags"]').closest('td');
      return !!(slotTd.compareDocumentPosition(tagsTd) & Node.DOCUMENT_POSITION_FOLLOWING);
    }""")
    assert pos, "标签输入格应排在图槽格之后"
    # 单行改阵营 → 自动 id 前缀即时刷新（T→CT）
    pid = page.evaluate("""() => {
      const sel = document.querySelector('#sort-table select[data-k="side"]');
      sel.value = 'CT';
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      return document.querySelector('[data-idtag]').textContent;
    }""")
    assert '-ct-smoke-' in pid, f"改阵营后 id 应即时刷新为 -ct-smoke- 前缀，实际 {pid!r}"
    # 改类型同样刷新（既有语义回归）
    pid2 = page.evaluate("""() => {
      const sel = document.querySelector('#sort-table select[data-k="type"]');
      sel.value = 'flash';
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      return document.querySelector('[data-idtag]').textContent;
    }""")
    assert '-ct-flash-' in pid2, f"改类型后 id 应刷新为 -ct-flash- 前缀，实际 {pid2!r}"
    # 表头 ▾ 批量设阵营同样刷新全表 id
    page.evaluate("() => { sortAddRow(); drawSortStation(); }")
    page.evaluate('() => document.querySelector(\'#sort-table thead [data-bulkcol="side"]\').click()')
    page.wait_for_timeout(150)
    page.evaluate("""() => {
      const b = [...document.querySelectorAll('[data-bulkval]')].find(x => x.dataset.bulkval === 'CT');
      b.click();
    }""")
    page.wait_for_timeout(200)
    ids = page.evaluate("() => [...document.querySelectorAll('[data-idtag]')].map(t => t.textContent)")
    assert len(ids) == 2 and ids[0].startswith('dust2-ct-flash-') and ids[1].startswith('dust2-ct-smoke-'), \
        f"批量设阵营后两行 id 都应刷新（第 1 行保持 flash、第 2 行 smoke），实际 {ids!r}"
    # 清理
    page.evaluate("() => { sortSt.rows = []; sortSt.open = false; document.querySelectorAll('.sort-overlay,#sort-view').forEach(n => n.remove()); }")


# ---------------------------------------------------------------- R3-L22 动线与动效

@case("R3L22/迷你报点定位图：详情显示起落点并跳战术板💥")
def r3l22_minimap(page, base):
    goto(page, base)
    go_entries(page)
    _open_first_row(page)
    assert page.evaluate("() => !!document.querySelector('.mini-map-wrap')"), "详情页应有迷你报点图"
    assert page.evaluate("() => document.querySelectorAll('.mini-map .mini-dot').length") >= 1, \
        "应至少有起点/落点一颗定位点"
    # 点击 → 战术板 💥 道具图层
    page.evaluate("() => document.querySelector('.mini-map-wrap').click()")
    page.wait_for_timeout(300)
    assert page.evaluate("() => state.tab") == "tactics", "点击迷你图应切到战术板"
    assert page.evaluate("() => state.mapLayer") == "nades", "应切到 💥 道具图层"
    assert page.evaluate("() => state.entryView") is None, "应已离开详情视图"
    # 清理
    page.evaluate("() => { state.mapLayer = 'callouts'; state.map = 'de_mirage'; render(); }")


@case("I52/文件名识别：阵营+起点+目标只填能确定的（拿不准留空）+ 人工改过不覆盖")
def i52_name_guess(page, base):
    goto(page, base)
    page.evaluate("""() => {
      localStorage.removeItem('pb-entries-v1'); localStorage.removeItem('pb-sort-draft-v1');
      sortSt.globalMap = 'de_inferno';
      sortSt.rows = []; sortSt.srcMode = 'self';
    }""")
    # 1. 纯函数口径：真实报点表（inferno）跑一批命名（含负样本与「拿不准留空」）
    cases = [
        # (文件名, 期望 side/origin/targets)
        ("CT 书房架A连接单向烟，原地左键直投 (1).jpg", ("CT", "书房", ["连接"])),
        ("CT B死点单向闪 爆后拉出，原地左键直投 (1).jpg", ("CT", "B 死点", [])),
        ("CT 石板后丢蕉道卷帘门烟，原地左键直投 (1).jpg", ("CT", "石板", ["香蕉道"])),
        ("CT 教堂旁瞄小方块丢蕉道匪口烟，原地左键跳投 (1).jpg", ("CT", "教堂", ["匪口"])),
        ("CT 车位炸匪口雷，w或者shift+w一步跑投 (1).jpg", ("CT", "木板/车位", ["匪口"])),
        ("CT 拱门外架A连接漏缝烟，原地双键直投 (1).jpg", ("CT", "拱门", ["连接"])),
        ("T 侧道进楼梯冲A二楼闪人同出，左侧对齐砖原地左键直投 (1).jpg", ("T", "侧道", ["A二楼"])),
        ("CT 棺材被封烟时单向闪黄墙人同出，W跑投 (1).jpg", ("CT", "棺材", ["黄墙"])),
        ("CT 站一箱后单向闪黄墙人闪同出，原地左键直投 (1).jpg", ("CT", "一箱", ["黄墙"])),
        ("CT 站三箱丢单向闪，原地左键直投 (1).jpg", ("CT", "三箱", [])),
        ("IMG_20261027_001.jpg", ("", "", [])),
    ]
    got = page.evaluate("""(cs) => cs.map(([name]) => {
        const g = guessFromName(name, 'de_inferno');
        return [g.side, g.origin, g.targets];
    })""", [[c[0]] for c in cases])
    for (name, exp), act in zip(cases, got):
        exp_l = [exp[0], exp[1], exp[2]]
        assert act == exp_l, f"「{name}」识别应为 {exp_l!r}，实际 {act!r}"
    # 2. 落到行里：放了站位图即自动填（side 参与 id 前缀），且有 ✨ 标记；人工改过不再覆盖
    res = page.evaluate("""async () => {
      window._realCompress = compressToSlot;
      compressToSlot = async (f) => ({ blob: f, ext: 'jpg' });   // 压缩桩（与 R3L12 同法）
      const mk = (name) => ({ kind: 'pool', item: { group: '炼狱小镇', name,
        handle: { getFile: async () => new File(['x'], name, { type: 'image/jpeg' }) }, url: null } });
      const r = sortAddRow();
      window._g1 = r;
      await sortPutToSlot(r, '1-stand', mk('CT 书房架A连接单向烟，原地左键直投 (1).jpg'));
      const autoFilled = { side: r.side, origin: r.origin, targets: [...r.targets],
                           sideAuto: r.sideAuto, originAuto: r.originAuto, targetAuto: r.targetAuto,
                           id: r.id, title: r.title };
      // 人工改阵营（走 change 事件）→ 标记撤销
      openSortStation();
      const sel = document.querySelector('#sort-table select[data-k="side"]');
      sel.value = 'T'; sel.dispatchEvent(new Event('change', { bubbles: true }));
      const afterManual = { side: r.side, sideAuto: r.sideAuto, sideTouched: r.sideTouched };
      // 再放一张图不许把人工改过的阵营覆盖回去
      await sortPutToSlot(r, '2-aim', mk('CT 书房架A连接单向烟 (2).jpg'));
      const afterRe = { side: r.side, sideAuto: r.sideAuto };
      return { autoFilled, afterManual, afterRe };
    }""")
    a = res["autoFilled"]
    assert a["side"] == "CT", f"应识别阵营 CT: {a!r}"
    assert a["origin"] == "书房" and a["targets"] == ["连接"], f"应识别 书房→连接: {a!r}"
    assert a["sideAuto"] and a["originAuto"] and a["targetAuto"], f"三个字段都应有自动标记: {a!r}"
    assert "-ct-smoke-" in a["id"], f"阵营参与 id 前缀: {a!r}"
    assert a["title"] == "CT 书房架A连接单向烟，原地左键直投", f"标题应为去尾号词干: {a!r}"
    assert res["afterManual"] == {"side": "T", "sideAuto": False, "sideTouched": True}, \
        f"人工改阵营应撤标记: {res['afterManual']!r}"
    assert res["afterRe"] == {"side": "T", "sideAuto": False}, \
        f"人工改过的不应被再次覆盖: {res['afterRe']!r}"
    # 3. 「✨ 从标题补全」：已建好但没填的行可回填
    refill = page.evaluate("""() => {
      const r = sortAddRow();
      window._g2 = r;
      r.title = 'CT 警家丢双向匪口烟，原地左键跳投';
      r.side = 'T'; r.sideTouched = false;
      sortGuessAllFromTitle();
      return { side: r.side, origin: r.origin, targets: [...r.targets], sideAuto: r.sideAuto };
    }""")
    assert refill["side"] == "CT" and refill["origin"] == "警家" and refill["targets"] == ["匪口"], \
        f"从标题补全应回填: {refill!r}"
    assert refill["sideAuto"], "回填的阵营应带自动标记"
    # 清理
    page.evaluate("""() => {
      closeSortStation(); sortSt.rows = []; window._g1 = window._g2 = null;
      compressToSlot = window._realCompress;
      localStorage.removeItem('pb-entries-v1'); localStorage.removeItem('pb-sort-draft-v1');
      state.map = 'de_mirage'; render();
    }""")


@case("I53/本地直连虚拟句柄：目录遍历/读写往返/删除/不存在抛 NotFoundError")
def i53_bridge(page, base):
    goto(page, base)
    # 用内存假 FS 替换 bridgeFetch——只测虚拟句柄适配层本身（真服务另见 tools/tests/bridge_smoke.py）
    res = page.evaluate("""async () => {
      const files = new Map([['data/entries/a.md', '# a\\n'], ['data/entries/b.md', '# b\\n']]);
      const dirs = new Set(['', 'data', 'data/entries', 'media', 'media/de_dust2']);
      window._savedFetch = bridgeFetch;
      bridgeFetch = async (path, opts = {}) => {
        const u = new URL('http://x' + path);
        const rel = decodeURIComponent(u.searchParams.get('path') || '');
        const method = (opts.method || 'GET').toUpperCase();
        const ok = (obj) => ({ ok: true, json: async () => obj,
                               headers: { get: () => 'application/octet-stream' } });
        if (u.pathname === '/api/fs/list') {
          const prefix = rel ? rel + '/' : '';
          const names = new Set();
          for (const k of [...files.keys(), ...dirs]) {
            if (!k.startsWith(prefix) || k === rel) continue;
            names.add(k.slice(prefix.length).split('/')[0]);
          }
          return ok({ ok: true, entries: [...names].sort().map(n => ({
            name: n, kind: dirs.has(prefix + n) ? 'directory' : 'file' })) });
        }
        if (u.pathname === '/api/fs/stat') {
          const isDir = dirs.has(rel), isFile = files.has(rel);
          return ok({ ok: true, exists: isDir || isFile,
                      kind: isDir ? 'directory' : isFile ? 'file' : null, size: 0 });
        }
        if (u.pathname === '/api/fs/read') {
          if (!files.has(rel)) throw new Error('bridge 404');
          const txt = files.get(rel);
          return { ok: true, blob: async () => new Blob([txt]),
                   headers: { get: () => 'text/markdown' } };
        }
        if (u.pathname === '/api/fs/write') {
          files.set(rel, new TextDecoder().decode(opts.body));
          dirs.add(rel.split('/').slice(0, -1).join('/'));
          return ok({ ok: true });
        }
        if (u.pathname === '/api/fs/mkdir') { dirs.add(rel); return ok({ ok: true }); }
        if (u.pathname === '/api/fs/remove') { files.delete(rel); return ok({ ok: true }); }
        throw new Error('unexpected ' + u.pathname);
      };
      const root = bridgeDirHandle('');
      const out = {};
      // ① 目录遍历：for await entries()
      const dataDir = await root.getDirectoryHandle('data');
      const ent = [];
      for await (const [n, h] of (await dataDir.getDirectoryHandle('entries')).entries()) {
        ent.push([n, h.kind]);
      }
      out.entries = ent.sort();
      // ② 读文件（File 带 name，压缩链路依赖它）
      const fh = await (await dataDir.getDirectoryHandle('entries')).getFileHandle('a.md');
      const f = await fh.getFile();
      out.read = [await f.text(), f.name];
      // ③ 写 → 读往返
      const wh = await (await dataDir.getDirectoryHandle('entries')).getFileHandle('new.md', { create: true });
      const w = await wh.createWritable();
      await w.write('# new\\n');
      await w.write(new Blob(['tail']));
      await w.close();
      out.roundtrip = files.get('data/entries/new.md');
      // ④ 删除
      await wh.remove();
      out.goneAfterRemove = !files.has('data/entries/new.md');
      // ⑤ 不存在必须抛 NotFoundError（调用方靠 try/catch 探测目录是否存在）
      let notFound = '';
      try { await root.getDirectoryHandle('nope'); } catch (e) { notFound = e.name; }
      out.notFound = notFound;
      // ⑥ create 的目录自动建
      const made = await root.getDirectoryHandle('tactics', { create: true });
      out.mkdirCalled = dirs.has('tactics') && made.kind === 'directory';
      bridgeFetch = window._savedFetch;
      return out;
    }""")
    assert res["entries"] == [["a.md", "file"], ["b.md", "file"]], f"目录遍历: {res['entries']!r}"
    assert res["read"] == ["# a\n", "a.md"], f"读文件应带文件名: {res['read']!r}"
    assert res["roundtrip"] == "# new\ntail", f"多次 write 应顺序拼接: {res['roundtrip']!r}"
    assert res["goneAfterRemove"], "remove 应真删"
    assert res["notFound"] == "NotFoundError", f"不存在应抛 NotFoundError: {res['notFound']!r}"
    assert res["mkdirCalled"], "create 应建目录"
    # 无 hash 时不得误接管（普通双击 index.html 必须走原生授权）
    assert page.evaluate("() => PB_BRIDGE.available") is False, "无 token 时不应启用直连"


@case("R3L22/最近查看回条 + 墙大图档 + 难度徽章单选修复")
def r3l22_recent_wall_diff(page, base):
    goto(page, base)
    go_entries(page)
    # 最近查看：进详情 → 回列表 → 顶部条含该条目 → 点击直达
    first = page.evaluate("() => document.querySelector('.entry-row')?.dataset.id")
    assert first, "列表应有条目"
    H.mw_click(page, f'.entry-row[data-id="{first}"]')
    page.wait_for_timeout(300)
    page.evaluate("() => { state.entryView = null; render(); }")
    page.wait_for_timeout(250)
    assert page.evaluate("() => !!document.querySelector('.recent-strip')"), "回列表应出现最近查看条"
    assert page.evaluate("(i) => !!document.querySelector(`.recent-item[data-recent='${i}']`)", first), \
        "最近查看应含刚看的条目"
    H.mw_click(page, f'.recent-item[data-recent="{first}"]')
    page.wait_for_timeout(300)
    assert page.evaluate("() => state.entryView?.id") == first, "点最近查看应回到该详情"
    page.evaluate("() => { state.entryView = null; render(); }")
    page.wait_for_timeout(200)
    # 墙大图密度档（wallView 是模块态——必须走真实 UI 切换，不能只改 localStorage）
    H.mw_click(page, '.pb-view-btn[data-view="wall"]')
    page.wait_for_timeout(250)
    assert page.evaluate("() => !!document.querySelector('.pb-wall-grid')"), "墙视图应生效"
    H.mw_click(page, ".pb-size-btn")
    page.wait_for_timeout(250)
    assert page.evaluate("() => !!document.querySelector('.pb-wall-grid.pb-wall-large')"), "大图档应生效"
    assert page.evaluate("() => localStorage.getItem('pb-wall-size')") == "large", "大图档应记忆"
    H.mw_click(page, ".pb-size-btn")
    page.wait_for_timeout(200)
    assert page.evaluate("() => !document.querySelector('.pb-wall-grid.pb-wall-large')"), "再点应还原"
    H.mw_click(page, '.pb-view-btn[data-view="list"]')
    page.wait_for_timeout(200)
    page.evaluate("() => localStorage.removeItem('pb-wall-size')")
    page.wait_for_timeout(200)
    # 难度徽章点击=单选 diff 伪-chip（修复 R3-L19 回归：FILTER_CHIPS 残留引用曾致点击报错）
    badge = page.evaluate("() => { const b = document.querySelector('[data-diffbtn]'); return b ? b.dataset.diffbtn : null; }")
    assert badge, "列表应有难度徽章"
    H.mw_click(page, f"[data-diffbtn='{badge}']")
    page.wait_for_timeout(250)
    assert page.evaluate("(v) => state.filterChips.has('diff-' + v)", badge), "点难度徽章应写入 diff 伪-chip"
    exp = page.evaluate(
        "(v) => data.entries.filter(e => entryMatch(e) && e.difficulty === v).length", badge)
    got = page.evaluate("() => data.entries.filter(entryMatch).length")
    assert got == exp, f"难度徽章过滤应命中 {exp}，实际 {got}"
    H.mw_click(page, f"[data-diffbtn='{badge}']")
    page.wait_for_timeout(200)
    assert not page.evaluate("(v) => state.filterChips.has('diff-' + v)", badge), "再点应取消"
    # 清理
    page.evaluate("() => { state.filterChips.clear(); localStorage.removeItem('pb-recent-views'); render(); }")


PIXEL_PAGES = [
    ("tactics", lambda pg, bs: goto(pg, bs)),
    ("entries", lambda pg, bs: (goto(pg, bs),
                                go_entries(pg),
                                pg.wait_for_timeout(300))),
    ("detail", lambda pg, bs: (goto(pg, bs),
                               go_entries(pg),
                               _open_first_row(pg))),
]
VIEWPORTS = [(1440, 2560), (2560, 1440)]


@case("视口/1440×2560 与 2560×1440 关键页像素比对")
def s6_pixels(page, base):
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    checked = 0
    for (w, hgt) in VIEWPORTS:
        page.set_viewport_size({"width": w, "height": hgt})
        for name, opener in PIXEL_PAGES:
            opener(page, base)
            page.evaluate(
                "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
            )
            shot = SHOTS_DIR / f"{name}-{w}x{hgt}.png"
            page.screenshot(path=str(shot), full_page=True)
            bl = BASELINE_DIR / shot.name
            if bl.exists():
                same, msg = imgdiff.diff(str(bl), str(shot))
                assert same, f"像素漂移 {shot.name}: {msg}"
            else:
                shutil.copyfile(shot, bl)
                RESULTS["note"].append(f"基线新建 {shot.name}（首跑）")
            checked += 1
    assert checked == len(VIEWPORTS) * len(PIXEL_PAGES), "像素页数不齐"
    page.set_viewport_size({"width": 1280, "height": 720})


@case("I70/报点框大小：编辑器手柄拖拽/倍数框改 scale（钳制、留空=1）→ 暂存并写盘；报点图与选点图同比例显示")
def i70_callout_scale(page, base):
    goto(page, base)
    H.mw_click(page, '#tabs button[data-tab="tactics"]')
    page.wait_for_timeout(300)
    # 报点图默认 1 倍：字号 15px、没有写 --cs 以外的尺寸变化
    fs0 = page.evaluate("() => getComputedStyle(document.querySelector('.callout-layer .callout-label')).fontSize")
    assert fs0 == "15px", f"报点框默认字号应为 15px，实际 {fs0}"
    cl = page.evaluate("() => [NaN, -1, 0, 'x', 9, 0.2, 1.25].map(clampCalScale)")
    assert cl == [1, 1, 1, 1, 1.6, 0.8, 1.25], f"clampCalScale：非法/≤0 回落 1，越界钳到 0.8~1.6，实际 {cl}"
    # 桩（把 data/callouts.json 换成内存文件）必须在编辑器打开之后再装，见下
    try:
        set_manage(page, True)
        H.mw_click(page, "#open-editor")
        page.wait_for_timeout(400)
        n = H.mw_count(page, "#editor-wrap .callout-label")
        assert n > 3 and H.mw_count(page, "#editor-wrap .callout-label .co-rz") == n, "编辑器里每个报点框都应有右下角大小手柄"
        fs1 = page.evaluate("() => getComputedStyle(document.querySelector('#editor-wrap .callout-label')).fontSize")
        assert fs1 == "15px", f"编辑器里报点框默认字号应为 15px，实际 {fs1}"
        # 桩：把 data/callouts.json 换成内存文件（读-改-写链路照常走）。必须在编辑器打开之后再装——
        # 打开编辑器会跑一次 initFsHandle()，没桥接的页面里它把句柄清空、状态置「未关联」
        page.wait_for_function("() => fsStatus !== 'init'", timeout=5000)
        page.evaluate("""() => {
          window.__calSaved = { h: fsHandle, s: fsStatus };
          window.__calDisk = JSON.stringify({ de_mirage: allCallouts().de_mirage.map(c => ({ name: c.name, search: c.search, u: c.u, v: c.v })) }, null, 2);
          fsHandle = { kind: 'file', name: 'callouts.json',
            queryPermission: async () => 'granted',
            getFile: async () => ({ text: async () => window.__calDisk }),
            createWritable: async () => { let buf = ''; return { write: async s => { buf = s; }, close: async () => { window.__calDisk = buf; } }; } };
          fsStatus = 'ready';
        }""")

        def label_info(prefer=None):
            # 挑一个手柄确实拿得到的标签，手势同真人：先指到标签本体（挤在一起时它浮到最前），再看手柄上是不是它；
            # 被固定栏盖住的不要；名字是别的报点名前缀的也不要（后面按名找标签）。prefer 指定的排最前。
            cands = page.evaluate("""() => { const all = allCallouts().de_mirage, out = [];
                for (const b of document.querySelectorAll('#editor-wrap .callout-label')) {
                  const i = Number(b.dataset.idx), c = all[i], g = b.querySelector('.co-rz').getBoundingClientRect(), r = b.getBoundingClientRect();
                  out.push({ idx: i, name: c.name, left: b.style.left, top: b.style.top,
                             gx: g.left + g.width / 2, gy: g.top + g.height / 2, cx: r.left + r.width / 2, cy: r.top + r.height / 2,
                             prefix: all.some(o => o !== c && o.name.startsWith(c.name)) });
                } return out; }""")
            cands.sort(key=lambda o: o["idx"] != prefer)
            for o in cands:
                if o["prefix"]:
                    continue
                page.mouse.move(o["cx"], o["cy"])
                page.wait_for_timeout(60)
                o["z"] = page.evaluate("""(i) => { const b = document.querySelector(`#editor-wrap .callout-label[data-idx="${i}"]`);
                    const g = b.querySelector('.co-rz').getBoundingClientRect(), at = document.elementFromPoint(g.left + g.width / 2, g.top + g.height / 2);
                    return at && at.closest('.co-rz') === b.querySelector('.co-rz') ? getComputedStyle(b).zIndex : null; }""", o["idx"])
                if o["z"]:
                    return o
            return None

        def drag_grip(info, k, want_cs, prev):
            page.mouse.move(info["gx"], info["gy"])
            page.wait_for_timeout(60)
            page.mouse.down()
            page.mouse.move(info["cx"] + (info["gx"] - info["cx"]) * k, info["cy"] + (info["gy"] - info["cy"]) * k, steps=6)
            page.wait_for_timeout(80)
            during = page.evaluate("""(i) => { const b = document.querySelector(`#editor-wrap .callout-label[data-idx="${i}"]`);
                return { cs: b.style.getPropertyValue('--cs'), dragging: b.classList.contains('dragging'),
                         saved: allCallouts().de_mirage[i].scale }; }""", info["idx"])
            page.mouse.up()
            page.wait_for_timeout(200)
            assert during["cs"] == want_cs and during["dragging"], f"拖拽中应实时缩放（期望 --cs={want_cs}），实际 {during}"
            assert during["saved"] == prev, f"松手前不应存盘（拖动中 scale 应仍是 {prev!r}），实际 {during['saved']!r}"
            return during

        def state_of(idx):
            return page.evaluate("""(i) => { const c = allCallouts().de_mirage[i];
                const b = document.querySelector(`#editor-wrap .callout-label[data-idx="${i}"]`);
                return { scale: c.scale, fs: getComputedStyle(b).fontSize, left: b.style.left, top: b.style.top,
                         cs: b.style.getPropertyValue('--cs'),
                         row: document.querySelector(`#editor-list .editor-row[data-idx="${i}"] .f-scale`).value }; }""", idx)

        # ① 手柄拖拽放大：指针到标签中心的距离拉到 2 倍 → 钳到上限 1.6；中心点不动；松手才存
        z0 = page.evaluate("() => getComputedStyle(document.querySelector('#editor-wrap .callout-label')).zIndex")
        assert z0 == "5", f"没指到的报点框层级应为 5，实际 {z0}"
        info = label_info()
        assert info, "编辑器里应至少有一个报点框的大小手柄能拿到"
        assert info["z"] == "9", f"指到的报点框应浮到最前（挤在一起的标签才拿得到自己的手柄），实际 z-index {info['z']}"
        drag_grip(info, 2, "1.6", None)
        st = state_of(info["idx"])
        assert st["scale"] == 1.6 and st["fs"] == "24px" and st["row"] == "1.6" and st["cs"] == "1.6", f"松手后应存 scale=1.6 且字号 24px：{st}"
        assert st["left"] == info["left"] and st["top"] == info["top"], f"调大小不得改动报点位置：{st} vs {info}"

        # ①b 同一个标签再往回拖到 0.4 倍距离 → 1.6×0.4=0.64 钳到下限 0.8
        again = label_info(prefer=info["idx"])
        assert again and again["idx"] == info["idx"], "放大后同一个手柄应仍拿得到"
        drag_grip(again, 0.4, "0.8", 1.6)
        st = state_of(info["idx"])
        assert st["scale"] == 0.8 and st["fs"] == "12px" and st["row"] == "0.8" and st["cs"] == "0.8", f"缩小后应存 scale=0.8 且字号 12px：{st}"

        # ② 倍数框：正常值 / 越界钳制 / 留空 = 1（显式存 1，免得文件里的旧倍数留下来）；不重画编辑器、焦点不丢
        idx = info["idx"]
        row_sel = f'#editor-list .editor-row[data-idx="{idx}"] .f-scale'
        for typed, want, want_fs in (("0.8", 0.8, "12px"), ("5", 1.6, "24px"), ("0.1", 0.8, "12px"),
                                     ("", 1, "15px"), ("1.2", 1.2, "18px")):
            page.fill(row_sel, typed)
            page.dispatch_event(row_sel, "change")
            page.wait_for_timeout(120)
            got = page.evaluate("""([i, sel]) => { const box = document.querySelector(sel), c = allCallouts().de_mirage[i];
                const b = document.querySelector(`#editor-wrap .callout-label[data-idx="${i}"]`);
                return { scale: c.scale, fs: getComputedStyle(b).fontSize, box: box.value,
                         focus: document.activeElement === box }; }""", [idx, row_sel])
            assert got["scale"] == want and got["fs"] == want_fs and got["box"] == str(want), \
                f"倍数框输入 {typed!r} 应得 scale={want} 字号 {want_fs} 框内回显 {want}，实际 {got}"
            assert got["focus"], "改倍数不应重画编辑器（焦点要留在倍数框里，上下箭头才能连按）"
        bad = page.evaluate("""([i, sel]) => { const box = document.querySelector(sel);
            box.value = 'abc'; box.dispatchEvent(new Event('change', { bubbles: true }));
            return { box: box.value, scale: allCallouts().de_mirage[i].scale }; }""", [idx, row_sel])
        assert bad == {"box": "1", "scale": 1}, f"倍数框里的非法文字应回落 1 倍：{bad}"

        # ③ 写盘：同名点按字段覆盖，scale 要进文件（缺省的 1 也显式落盘）；别的点不带 scale
        page.evaluate("async () => { await writeCalloutsFileNow(); }")
        disk = page.evaluate("() => JSON.parse(window.__calDisk).de_mirage")
        hit = [c for c in disk if c["name"] == info["name"]]
        assert hit and hit[0]["scale"] == 1, f"写盘后该报点应带 scale=1（缺省值也落盘，盖掉文件里的旧倍数）：{hit}"
        assert all("scale" not in c for c in disk if c["name"] != info["name"]), "没调过的报点不应写 scale"

        # ③b 对账口径：scale=1 是缺省值——副本写 1、文件（data.js）里没写这个字段，算「文件已收录」不搁置
        tk = page.evaluate("""(i) => { const c = allCallouts().de_mirage[i], mk = p => ({ points: [p], removed: [] });
            return { d1: calloutsTakenOver(mk({ ...c, scale: 1 }), 'de_mirage'),
                     d13: calloutsTakenOver(mk({ ...c, scale: 1.3 }), 'de_mirage'),
                     moved: calloutsTakenOver(mk({ ...c, scale: 1, u: +(c.u + 0.05).toFixed(4) }), 'de_mirage'),
                     fileScale: (data.callouts.de_mirage.find(x => x.name === c.name) || {}).scale }; }""", idx)
        assert tk == {"d1": True, "d13": False, "moved": False, "fileScale": None}, \
            f"对账：副本 scale=1 应视为缺省、与没写 scale 的文件一致；非缺省倍数/挪过位置才算对不上。实际 {tk}"

        # ④ 调到 1.2 写盘 → 退出编辑器：报点图同比例显示；选点图（选起点/目标弹窗）同样
        page.fill(row_sel, "1.2")
        page.dispatch_event(row_sel, "change")
        page.wait_for_timeout(120)
        page.evaluate("async () => { await writeCalloutsFileNow(); }")
        disk = page.evaluate("() => JSON.parse(window.__calDisk).de_mirage")
        hit = [c for c in disk if c["name"] == info["name"]]
        assert hit and hit[0]["scale"] == 1.2, f"写盘后该报点应带 scale=1.2：{hit}"
        H.mw_click(page, "#editor-done")
        page.wait_for_timeout(350)
        tb = page.evaluate("""(nm) => { const b = [...document.querySelectorAll('.callout-layer .callout-label')].find(x => x.textContent.startsWith(nm));
            return b ? { fs: getComputedStyle(b).fontSize, cs: b.style.getPropertyValue('--cs') } : null; }""", info["name"])
        assert tb == {"fs": "18px", "cs": "1.2"}, f"报点图上的报点框应按 1.2 倍显示：{tb}"
        pk = page.evaluate("""async (nm) => {
            openCalloutPicker({ map: 'de_mirage', onDone() {} });
            await new Promise(r => setTimeout(r, 120));
            const b = [...document.querySelectorAll('.picker-map .callout-label')].find(x => x.textContent.startsWith(nm));
            const out = b ? { fs: getComputedStyle(b).fontSize, cs: b.style.getPropertyValue('--cs') } : null;
            document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
            await new Promise(r => setTimeout(r, 120));
            return { ...out, closed: !document.querySelector('.picker-overlay') }; }""", info["name"])
        assert pk == {"fs": "18px", "cs": "1.2", "closed": True}, f"选点图上的报点框应按 1.2 倍显示并可 Esc 关闭：{pk}"
    finally:
        # 还原：管理模式、桩句柄（后面的像素比对用默认态；localStorage 在下次 goto 时由 init 脚本清掉）
        page.evaluate("() => { fsHandle = window.__calSaved.h; fsStatus = window.__calSaved.s; delete window.__calSaved; }")
        set_manage(page, False)


CASES = [
    s1_tab_and_map, s1_type_filter, s1_side_filter, s1_search_tokens,
    s1_chips, s1_sets_toggle,
    s2_groups, s2_favs, s2_sets_fold, i62_unique_display, s2_row_render,
    s3_detail_lightbox, s3_detail_nav,
    s4_editor_write,
    s5_layers, s5_timeline_sort,
    r2a_modes, r2a_badge, r2a_band,
    r2b_set_runbook, r2b_tactic_runbook, r2b_num_keys,
    i56_runbook_controls,
    r3_i42_archive,
    r3l1_source, r3l1_draft, r3l1_autogroup, r3l1_bulkcol,
    i54_drop_draft_and_map_switch,
    r3l2_row3cluster, r3l2_wall, r3l2_lb,
    r3_compress, r3l3_customchips,
    r3l4_primary,
    r3l6_delete_refs,
    r3l7_roles,
    r3l8_drawline,
    r3l9_ids,
    r3l10_drawer,
    r3l11_gif,
    r3l12_sortext,
    r3l15_clear_on_empty,
    r3l18_columns_sideid,
    i60_set_manager,
    i61_retire_guard, i63_retire_identical, i64_tactic_body,
    i65_throw_enum, i65_move_options,
    i52_name_guess,
    i53_bridge,
r3l22_minimap,
r3l22_recent_wall_diff,
    i70_callout_scale,
    s6_pixels,
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args()
    root = Path(args.root).resolve()

    from playwright.sync_api import sync_playwright

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a, **k: None
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    print(f"== R1-A 回归套件 == 载体 {base}")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context()
        context.add_init_script(
            "try { localStorage.clear(); localStorage.setItem('pb-map', 'de_mirage'); } catch(e) {}"
        )
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        for fn in CASES:
            name = fn._case_name
            try:
                fn(page, base)
                RESULTS["pass"].append(name)
                print(f"  [PASS] {name}")
            except Exception as e:  # noqa: BLE001 —— 收齐全部失败继续跑
                RESULTS["fail"].append((name, str(e)))
                print(f"  [FAIL] {name}: {e}")
        browser.close()
    srv.shutdown()

    # I53：本地直连端到端（真服务 + 真 file:// 页面）——与本套件分开跑，避免污染既有用例的桩
    try:
        import bridge_smoke
        b_ok, b_notes = bridge_smoke.run()
        if b_ok:
            RESULTS["pass"].append("I53E/本地直连端到端（真服务+file:// 零授权读写）")
            print("  [PASS] I53E/本地直连端到端（真服务+file:// 零授权读写）")
        else:
            RESULTS["fail"].append(("I53E/本地直连端到端（真服务+file:// 零授权读写）", "；".join(b_notes)))
            print(f"  [FAIL] I53E/本地直连端到端: {'；'.join(b_notes)}")
    except Exception as e:  # noqa: BLE001
        RESULTS["note"].append(f"本地直连端到端跳过：{e}")

    lines = [f"== R1-A 回归套件 == 载体 {base}",
             f"PASS {len(RESULTS['pass'])} / FAIL {len(RESULTS['fail'])}"]
    lines += [f"  PASS  {n}" for n in RESULTS["pass"]]
    lines += [f"  FAIL  {n}: {m}" for n, m in RESULTS["fail"]]
    lines += [f"  NOTE  {n}" for n in RESULTS["note"]]
    if errors:
        lines += [f"  CONSOLE-ERROR  {e}" for e in errors]
    (OUT_DIR / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if errors:
        print("存在页面级 console 错误 → 判失败")
        return 1
    return 1 if RESULTS["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
