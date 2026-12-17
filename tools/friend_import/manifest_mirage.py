# -*- coding: utf-8 -*-
"""Mirage 试点清单（AI 整理结果，2026-12-16）。每颗道具一条；文件用「不含扩展名的文件名」引用。
投法词 → 三字段见 THROW；「跑一步/跑两步」按 W一步 记（原话保留在 raw 里）。"""

MAP = "Mirage"
MAP_KEY = "de_mirage"

# 署名：这批跑图收藏来自 B站 UP 主「Ste7en卡卡」（用户 2026-12-16 告知），经朋友转发；入库时 source 记这位 UP 主
CREATOR = "Ste7en卡卡"
CREATOR_URL = "https://space.bilibili.com/2802167"   # B 站主页（用户 2026-12-17 给出，去掉了跟踪参数）
SOURCE_KIND = "video"

THROW = {
    "跳投": ("lmb", "stand", "jump"), "站立扔": ("lmb", "stand", "direct"), "直接扔": ("lmb", "stand", "direct"),
    "蹲下直接扔": ("lmb", "crouch", "direct"), "蹲下扔": ("lmb", "crouch", "direct"), "蹲下跳投": ("lmb", "crouch", "jump"),
    "前跳投": ("lmb", "w", "jump"), "双键跳投": ("both", "stand", "jump"), "双键前跳投": ("both", "w", "jump"),
    "双键站立扔": ("both", "stand", "direct"), "双键扔": ("both", "stand", "direct"), "双键直接扔": ("both", "stand", "direct"),
    "蹲下双键跳投": ("both", "crouch", "jump"), "右键扔": ("rmb", "stand", "direct"), "右键跳投": ("rmb", "stand", "jump"),
    "走一步扔": ("lmb", "walk-step", "direct"), "走一步跳投": ("lmb", "walk-step", "jump"),
    "跑一步跳投": ("lmb", "walk-step", "jump"), "跑两步跳投": ("lmb", "walk-step", "jump"), "跑三步跳投": ("lmb", "walk-step", "jump"),
    "跑一步扔": ("lmb", "walk-step", "direct"), "跑两步扔": ("lmb", "walk-step", "direct"),
    "跑跳投": ("lmb", "run", "jump"), "跑丢": ("lmb", "run", "direct"),
    "静音走一步跳投": ("lmb", "shift-w", "jump"), "无声跳投": ("lmb", "shift-w", "jump"), "静音走": ("lmb", "shift-w", "direct"),
}

ITEMS = []


_D = object()


def N(folder, name, throw, target, *, side="T", origin="A1/A 门", o=None, typ=None, stand=None, aim=None,
      extra=(), set=None, tags=(), flags=(), include=True, note=None, cue=None, oneline=None, click=None, move=None, ot=None,
      action=None, aim_file=None, title=None, raw=None, result=_D):
    c, m, a = THROW[throw] if isinstance(throw, str) else throw
    typ = typ or ("smoke" if "烟" in name else "molotov" if "火" in name else "he" if "雷" in name else "flash")
    ITEMS.append({
        "folder": folder, "name": name, "raw": raw or name, "throwRaw": throw if isinstance(throw, str) else "自由描述",
        "side": side, "origin": origin, "o": o or origin, "target": list(target) if isinstance(target, (list, tuple)) else [target],
        "type": typ, "click": click or c, "move": move or m, "action": action or a,
        "stand": stand, "aim": aim if aim is not None else "瞄点", "aim_file": aim_file, "result": "效果图" if result is _D else result,
        "extra": list(extra), "set": set, "tags": list(tags), "flags": list(flags), "include": include,
        "note": note, "cue": cue, "oneline": oneline, "title": title,
    })


F = "A1口封警亭瀑布烟（跳投）"
N(F, "封警亭瀑布烟", "跳投", "警亭", o="A1口", stand="站位", tags=["瀑布"])

F = "A1口封跳台连接瀑布烟"
S = "A1口封跳台、连接瀑布烟"
N(F, "封跳台瀑布烟", "跳投", "跳台", o="A1口", stand="站位", aim_file="跳台瀑布烟瞄点（跳投）", set=S, tags=["瀑布"])
N(F, "封连接瀑布烟", "站立扔", "连接口", o="A1口", stand="站位", aim_file="连接瀑布烟瞄点（站立扔）", set=S, tags=["瀑布"])

F = "A1口封连接烟（跳投）"
N(F, "封连接烟", "跳投", "连接口", o="A1口")

F = "A1口封长箱瀑布烟（跳投）"
N(F, "封长箱瀑布烟", "跳投", "长箱", o="A1口", stand="730_20250917221403_1", aim_file="730_20250917221431_1",
  result="730_20250917221439_1", tags=["瀑布"],
  flags=["文件夹里的图只有时间戳编号，站位 / 瞄点 / 效果是我看图排的，请扫一眼对不对"])

F = "A1封跳台瀑布烟（站立扔）"
N(F, "封跳台瀑布烟", "站立扔", "跳台", o="A1", stand="站位", tags=["瀑布"])

F = "A1封连接烟、烧跳台三明治火"
S = F
N(F, "封连接烟", "跳投", "连接口", o="A1", stand="站位", aim_file="连接烟瞄点（跳投）", set=S)
N(F, "烧跳台三明治火", "前跳投", ["跳台", "三明治"], o="A1", stand="站位", aim_file="跳台三明治火瞄点（前跳投）", set=S)

F = "A1烧二楼上下火（走一步扔）"
N(F, "烧二楼上下火（瞄点①）", "走一步扔", "A 楼梯", o="A1", stand="站位", aim_file="瞄点1", result="效果图1", note="① 烧楼梯上方的平台")
N(F, "烧二楼上下火（瞄点②）", "走一步扔", "A 楼梯", o="A1", stand="站位", aim_file="瞄点2", result="效果图2", note="② 烧楼梯下方的箱子")

F = "A1烧跳台、三明治火（蹲下直接扔）"
N(F, "烧跳台三明治火", "蹲下直接扔", ["跳台", "三明治"], o="A1")

F = "A1里封连接防混烟、跳台烟"
S = F
N(F, "封跳台烟", "直接扔", "跳台", o="A1里", aim_file="跳台烟瞄点（直接扔）", set=S, tags=["防混"])
N(F, "封连接防混烟", "直接扔", "连接口", o="A1里", aim_file="连接烟瞄点（直接扔）", set=S, tags=["防混"])

F = "A二楼满烧二楼下火（跳投）"
N(F, "满烧二楼下火", "跳投", "忍者位", o="A二楼", origin="A 二楼 (宫殿)",
  flags=["落点朋友写『二楼下』（宫殿窗下那块），速查器报点表里没有这个名字，我先记到『忍者位』——不对请改"])

F = "A二楼烧二楼上下火（站立扔）"
N(F, "烧二楼上下火", "站立扔", "A 楼梯", o="A二楼", origin="A 二楼 (宫殿)", stand="站位（有烟一样）", aim_file="预瞄点",
  cue="有烟时一样扔")

F = "A二楼烧短箱包火（走一步扔）"
N(F, "烧短箱包火", "走一步扔", "短箱", o="A二楼", origin="A 二楼 (宫殿)", extra=["对点"])

F = "B二楼封B小烟（双键跳投）"
N(F, "封B小烟（瞄点①）", "双键跳投", "B 小", o="B二楼", origin="B 二楼", aim_file="瞄点1", result="效果图1")
N(F, "封B小烟（瞄点②）", "双键跳投", "B 小", o="B二楼", origin="B 二楼", aim_file="瞄点2", result="效果图2")

F = "B二楼封超市窗口烟改良版（跳投）"
N(F, "封超市窗口烟（改良版）", "跳投", "超市窗口", o="B二楼", origin="B 二楼", stand="站位", cue="改良版")

F = "B二楼封超市门口烟"
N(F, "封超市门口烟（蹲下跳投）", "蹲下跳投", "超市门", o="B二楼", origin="B 二楼", aim_file="瞄点1（蹲下跳投）",
  result="瞄点1效果图", extra=["瞄点1落点"])
N(F, "封超市门口烟（跳投）", "跳投", "超市门", o="B二楼", origin="B 二楼", aim_file="瞄点2（跳投）",
  result="瞄点2效果图", stand="瞄点2站位", extra=["瞄点2落点"])

F = "B二楼烧B包点外围火"
N(F, "烧B包点外围火（蹲下直投）", "蹲下直接扔", "B 包点", o="B二楼", origin="B 二楼", aim_file="瞄点1（蹲下直接扔）", result="效果图1")
N(F, "烧B包点外围火（走一步扔）", "走一步扔", "B 包点", o="B二楼", origin="B 二楼", aim_file="瞄点2（走一步扔）", result="效果图2")

F = "B二楼烧B包点外围火（站立扔）"
N(F, "烧B包点外围火", "站立扔", "B 包点", o="B二楼", origin="B 二楼")

F = "B二楼烧B小凹槽火（走一步扔）"
N(F, "烧B小凹槽火", "走一步扔", "B 小", o="B二楼", origin="B 二楼", note="烧 B 小的凹槽位")

F = "B二楼烧B小火（跳投）"
N(F, "烧B小火（站位①）", "跳投", "B 小", o="B二楼", origin="B 二楼", stand="站位1", aim_file="瞄点1", result="效果图1")
N(F, "烧B小火（站位②）", "跳投", "B 小", o="B二楼", origin="B 二楼", stand="站位2", aim_file="瞄点2", result="效果图2")

F = "B二楼盲丢阳台白车双烧火（直接扔）"
N(F, "盲丢阳台白车双烧火", "直接扔", ["阳台", "白车"], o="B二楼", origin="B 二楼", extra=["对点"], tags=["盲丢", "双烧"])

F = "B包封超市窗口烟（双键跳投）"
N(F, "封超市窗口烟", "双键跳投", "超市窗口", origin="B 包点", o="B包")

F = "B包点封超市窗口烟（跳投）"
N(F, "封超市窗口烟", "跳投", "超市窗口", origin="B 包点", o="B包点")

F = "B包点烧B二楼深火（跑一步扔）"
N(F, "烧B二楼深火", "跑一步扔", "B 二楼", origin="B 包点", o="B包点", note="下包后从 B 包点往二楼深处灌火（聊天栏确认是 T 扔的）")

F = "B口跳台封VIP烟（跳投）"
N(F, "封VIP烟", "跳投", "VIP", side="CT", origin="B 包点", o="B口跳台",
  flags=["阵营：聊天栏是 CT 扔的", "起点朋友叫『B口跳台』，截图里游戏地名是『房屋』，速查器报点表里没有——我先记到『B 包点』，请改正"])

F = "B小不漏身位烧B小包（跑一步跳投）"
N(F, "不漏身位烧B小包", "跑一步跳投", "B 小包位", origin="B 小", o="B小", note="不露身位")

F = "B小门洞瀑布烟"
for k, (aim, res, thr, tg, cue) in enumerate([
        ("瞄点1（4x竖线在黑点后）", "效果图1", ("lmb", "stand", "jump"), "B 二楼", "4x 竖线在黑点后"),
        ("瞄点2（跳投，注意1y）", "效果图2", "跳投", "B 小", "注意 1y"),
        ("瞄点3（蹲下跳投）", "效果图3", "蹲下跳投", "B 小", None)], 1):
    N(F, f"B小门洞瀑布烟（瞄点{'①②③'[k - 1]}）", thr, tg, origin="B 小", o="B小门洞", stand="站位1", aim_file=aim, result=res,
      tags=["瀑布"], cue=cue,
      flags=["三个瞄点各对应哪个落点是我看效果图猜的（朋友没写落点），请确认" + ("；瞄点①朋友没写投法，我按普通跳投记" if k == 1 else "")])

F = "VIP下烧小黑屋火（蹲下双键跳投）"
N(F, "烧小黑屋火", "蹲下双键跳投", "小黑屋", origin="VIP", o="VIP下", extra=["对点"],
  flags=["起点朋友叫『VIP下』，记到『VIP』", "这张截图是完美平台录的、没印阵营，按用途记 T"])

F = "VIP口封警家瀑布烟（双键跳投）"
N(F, "封警家瀑布烟（瞄点①）", "双键跳投", "警家", origin="VIP", o="VIP口", aim_file="瞄点1", result="效果图1", tags=["瀑布"])
N(F, "封警家瀑布烟（瞄点②）", "双键跳投", "警家", origin="VIP", o="VIP口", aim_file="瞄点2", result="效果图2", tags=["瀑布"])

F = "VIP口烧包点、死点（站立扔）"
N(F, "烧包点死点火", "站立扔", ["A 包点", "死点"], origin="VIP", o="VIP口",
  flags=["这张截图是完美平台录的、没印阵营，按用途记 T"])

F = "VIP过点瀑布单向烟（右键跳投）"
N(F, "VIP过点瀑布单向烟", "右键跳投", "VIP", origin="Jungle", o="丛林", tags=["单向", "瀑布", "过点"],
  flags=["起点 / 落点吃不准：聊天栏显示是站在『丛林』扔的，『VIP过点』我理解成封 VIP 过点的单向烟——请确认"])

F = "下水道封警家烟（前跳投）"
N(F, "封警家烟", "前跳投", "警家", origin="下水道", o="下水道")

F = "中路fake跳台、连接烟（跳投）"
S = F
N(F, "fake跳台烟", "跳投", "跳台", origin="中路", o="中路", stand="站位", aim_file="跳台烟瞄点", set=S, tags=["假烟"],
  flags=["『fake』我理解成假烟（做进攻的样子），请确认"])
N(F, "fake连接烟", "跳投", "连接口", origin="中路", o="中路", stand="站位", aim_file="连接烟瞄点", set=S, tags=["假烟"])

F = "中路封长箱瀑布烟（跳投）"
N(F, "封长箱瀑布烟", "跳投", "长箱", origin="中路", o="中路", tags=["瀑布"])

F = "中路封长箱警亭烟（前跳投）"
N(F, "封长箱警亭烟", "前跳投", ["长箱", "警亭"], origin="中路", o="中路")

F = "中路补VIP烟（站立扔）"
N(F, "补VIP烟", "站立扔", "VIP", origin="中路", o="中路", stand="站位", tags=["补烟"],
  flags=["这张截图是完美平台录的、没印阵营，按用途记 T"])

F = "匪出口封B小烟（跳投）"
N(F, "封B小烟", "跳投", "B 小", origin="中远匪口", o="匪出口",
  flags=["起点朋友叫『匪出口』，截图里游戏地名是『侧巷』，速查器报点表里没有——我先记到『中远匪口』，请改正",
         "这张截图是完美平台录的、没印阵营，按用途记 T"])

F = "匪口封B小防双驾烟（站立扔）"
N(F, "封B小防双驾烟", "站立扔", "B 小", origin="中远匪口", o="匪口", tags=["防双驾"],
  flags=["这张截图是完美平台录的、没印阵营，按用途记 T"])

F = "匪口封拱门内侧烟（跳投）"
N(F, "封拱门内侧烟", "跳投", "拱门", origin="中远匪口", o="匪口", note="落点在拱门靠里一侧",
  flags=["这张截图是完美平台录的、没印阵营，按用途记 T"])

F = "匪口封拱门跳台侧烟（跳投）"
N(F, "封拱门跳台侧烟", "跳投", "拱门", origin="中远匪口", o="匪口", note="落点在拱门靠跳台一侧")

F = "匪家A1封不外溢跳台、连接瀑布烟（跳投）"
S = F
N(F, "封跳台瀑布烟（不外溢）", "跳投", "跳台", origin="A1/A 门", o="匪家A1", aim_file="跳台烟瞄点", result="效果图2",
  extra=["效果图4"], set=S, tags=["瀑布"],
  flags=["文件夹里有 4 张效果图、2 个瞄点，哪张配哪个瞄点是我看画面排的，请扫一眼"])
N(F, "封连接瀑布烟（不外溢）", "跳投", "连接口", origin="A1/A 门", o="匪家A1", aim_file="连接烟瞄点", result="效果图3",
  extra=["效果图1"], set=S, tags=["瀑布"])

F = "匪家一点双用快速跳台烟、连接烟"
S = F
N(F, "快速跳台烟", "跳投", "跳台", origin="匪家", o="匪家", aim_file="跳台烟（跳投）", set=S, tags=["快速"])
N(F, "快速连接烟", "前跳投", "连接口", origin="匪家", o="匪家", aim_file="连接烟（前跳投）", set=S, tags=["快速"])

F = "匪家二楼口封跳台、连接烟（跳投）"
S = F
N(F, "封跳台烟", "跳投", "跳台", origin="A1/A 门", o="匪家二楼口", stand="站位", aim_file="跳台烟瞄点", set=S)
N(F, "封连接烟", "跳投", "连接口", origin="A1/A 门", o="匪家二楼口", stand="站位", aim_file="连接烟瞄点", set=S,
  flags=["文件夹叫『匪家二楼口』，但截图里聊天栏显示站位在『宫殿巷道』（A1 一带），我记到『A1/A 门』——请确认"])

F = "匪家垃圾桶封拱门烟（跳投）"
N(F, "封拱门烟", "跳投", "拱门", origin="垃圾桶", o="匪家垃圾桶")

F = "匪家封VIP快烟（前跳投）"
N(F, "封VIP快烟", "前跳投", "VIP", origin="匪家", o="匪家", aim_file="瞄点1", result=None,
  extra=["瞄点2", "瞄点3", "瞄点4"], tags=["快速"],
  note="四张图是同一个烟的 4 个瞄点（练习服显示飞行 7.68 / 8.22 / 7.81 / 7.78 秒），任选一个对着扔",
  flags=["没有效果图；4 张图是同一个烟的 4 个瞄点，我并成了一条（缺效果图，导入后会出现在待办的『缺基础图』里）"])

F = "匪家封快速跳台、连接烟"
S = F
N(F, "快速跳台烟", "跑两步跳投", "跳台", origin="匪家", o="匪家", aim_file="跳台烟瞄点（跑两步跳投）",
  result="跳台烟效果图", set=S, tags=["快速"])
N(F, "快速连接烟", "跳投", "连接口", origin="匪家", o="匪家", aim_file="连接烟瞄点（跳投）", result="连接烟效果图",
  set=S, tags=["快速"])

F = "匪家封拱门烟（跳投）"
N(F, "封拱门烟", "跳投", "拱门", origin="匪家", o="匪家")

F = "匪家扔跳台、连接快烟"
S = F
N(F, "快跳台烟", "跳投", "跳台", origin="匪家", o="匪家", aim_file="瞄点（跳投为跳台烟、前跳投为连接烟）", set=S,
  include=False, tags=["快速"],
  flags=["和『匪家一点双用快速跳台烟、连接烟』是同两颗烟（投法一样），这边两张共用一张瞄点图——默认不导，想保留请勾上"])
N(F, "快连接烟", "前跳投", "连接口", origin="匪家", o="匪家", aim_file="瞄点（跳投为跳台烟、前跳投为连接烟）", set=S,
  include=False, tags=["快速"])

F = "匪跳台封警家烟"
N(F, "封警家烟（站立扔）", "站立扔", "警家", origin="匪跳", o="匪跳台", aim_file="瞄点1（站立扔）", result="效果图1")
N(F, "封警家烟（跳投）", "跳投", "警家", origin="匪跳", o="匪跳台", aim_file="瞄点2（跳投）", result="效果图2")

F = "匪跳台扔二楼上下火（站立扔）"
N(F, "扔二楼上下火", "站立扔", "A 楼梯", origin="匪跳", o="匪跳台")

F = "拱门、跳台烧警亭死点火（跳投）"
S = F
N(F, "拱门烧警亭死点火", "跳投", ["警亭", "死点"], side="CT", origin="拱门", o="拱门", aim_file="拱门瞄点", result="效果图2", set=S)
N(F, "跳台烧警亭死点火", "跳投", ["警亭", "死点"], side="CT", origin="跳台", o="跳台", aim_file="跳台瞄点", result="效果图1", set=S)
ITEMS[-1]["flags"] = ITEMS[-2]["flags"] = ["阵营：聊天栏是 CT 扔的（回防烧警亭死点），记成 CT——请确认"]
ITEMS[-1]["flag_shared"] = True

F = "拱门烧长箱警家包（蹲下跳投）"
N(F, "烧长箱警家包火", "蹲下跳投", "长箱", origin="拱门", o="拱门", note="烧长箱旁的下包位")

F = "沙包封VIP口（站立扔）"
N(F, "封VIP口烟", "站立扔", "VIP", origin="沙袋", o="沙包")

F = "沙包封拱门内侧烟（站立扔）"
N(F, "封拱门内侧烟", "站立扔", "拱门", origin="沙袋", o="沙包", note="落点在拱门靠里一侧")

F = "沙包封警亭瀑布烟（跳投）"
N(F, "封警亭瀑布烟", "跳投", "警亭", origin="沙袋", o="沙包", tags=["瀑布"])

F = "沙包封超市窗口烟（跳投）"
N(F, "封超市窗口烟", "跳投", "超市窗口", origin="沙袋", o="沙包")

F = "沙袋封拱门内侧烟（站立扔）"
N(F, "封拱门内侧烟", "站立扔", "拱门", origin="沙袋", o="沙袋", include=False,
  flags=["和『沙包封拱门内侧烟（站立扔）』是同一颗烟——默认不导，想保留请勾上"])

F = "沙袋封长箱瀑布烟（跳投）"
N(F, "封长箱瀑布烟（瞄点①）", "跳投", "长箱", origin="沙袋", o="沙袋", aim_file="瞄点1", result="效果图1", tags=["瀑布"])
N(F, "封长箱瀑布烟（瞄点②）", "跳投", "长箱", origin="沙袋", o="沙袋", aim_file="瞄点2", result="效果图2", tags=["瀑布"])

F = "炸VIP烟雷（右键扔）"
N(F, "右键炸VIP雷", "右键扔", "VIP", side="CT", origin="警家", o="警家", typ="he",
  flags=["『烟雷』我理解成对着 VIP 的烟扔的高爆雷（截图里手里拿的是高爆手雷，CT 在警家右键扔的）——请确认"])

F = "爆弹位烧长箱火（走至左边墙消失跳投）"
N(F, "烧长箱火", ("lmb", "w", "jump"), "长箱", o="爆弹位", oneline="W 左键跳投：向前走到左边墙沿消失的那一下跳投",
  raw="走至左边墙消失跳投",
  flags=["起点朋友叫『爆弹位』，截图里游戏地名是『宫殿巷道』，记到『A1/A 门』", "这张截图是完美平台录的、没印阵营，按用途记 T"])

F = "白车封烧超市窗口烟火（站立扔）"
S = F
N(F, "封超市窗口烟", "站立扔", "超市窗口", origin="白车", o="白车", aim_file="超市窗口烟瞄点", result="超市窗口烟效果图", set=S)
N(F, "烧超市窗口火", "站立扔", "超市窗口", origin="白车", o="白车", aim_file="超市窗口火瞄点", result="超市窗口火效果图", set=S)

F = "警亭封A二楼烟（跑两步跳投）"
N(F, "封A二楼烟", "跑两步跳投", "A 二楼 (宫殿)", side="CT", origin="警亭", o="警亭", ot="A二楼")

F = "警家凉亭扔A二楼烟（跑一大步上箱子扔）"
N(F, "扔A二楼烟", ("lmb", "run", "direct"), "A 二楼 (宫殿)", side="CT", origin="警亭", o="警家凉亭", ot="A二楼",
  oneline="跑左键直投：跑一大步、踩上箱子后扔", raw="跑一大步上箱子扔",
  flags=["阵营吃不准：截图里练习时是 T 扔的，但这颗烟（警亭封宫殿窗口）按用途更像 CT 的——请选"])

F = "警家凉亭补拱门烟（站立扔）"
N(F, "补拱门烟", "站立扔", "拱门", side="T", origin="警亭", o="警家凉亭", tags=["补烟"],
  flags=["阵营吃不准：截图里是 T 扔的（像是下包后从警亭补的拱门烟），我照截图记了 T——请确认"])

F = "警家封长箱拆包烟（跳投）"
N(F, "封长箱拆包烟", "跳投", "长箱", side="CT", origin="警家", o="警家", tags=["拆包"])

F = "警家快速封B二楼烟（跑一步跳投）"
N(F, "快速封B二楼烟", "跑一步跳投", "B 二楼", side="CT", origin="警家", o="警家", tags=["快速"],
  flags=["这张截图是完美平台录的、没印阵营，按用途记 CT"])

F = "跳台烧L位火（跑一步跳投）"
N(F, "烧L位火", "跑一步跳投", "L 位", side="CT", origin="跳台", o="跳台", stand="站位",
  flags=["阵营：聊天栏是 CT 扔的，记成 CT——请确认"])

F = "长箱封A二楼烟（跑一步跳投）"
N(F, "封A二楼烟", "跑一步跳投", "A 二楼 (宫殿)", side="CT", origin="长箱", o="长箱", ot="A二楼",
  flags=["阵营吃不准：截图里练习时是 T 扔的，但这颗烟（长箱封宫殿窗口）按用途更像 CT 的——请选"])

F = "防混连接、跳台烟、三明治火"
S = F
N(F, "防混跳台烟", "跳投", "跳台", origin="A1/A 门", o="防混", aim_file="跳台烟瞄点（跳投）", set=S, tags=["防混"])
N(F, "防混连接烟", "前跳投", "连接口", origin="A1/A 门", o="防混", aim_file="连接烟瞄点（前跳投）", set=S, tags=["防混"])
N(F, "防混三明治火", "静音走一步跳投", "三明治", origin="A1/A 门", o="防混", aim_file="瞄点（静音走一步跳投）",
  result="三明治火效果图", set=S, tags=["防混"])
for it in ITEMS[-3:]:
    it["flags"] = ["文件夹名没写起点，截图里聊天栏显示站位在『宫殿巷道』，记到『A1/A 门』——请确认"]
    it["flag_shared"] = True
