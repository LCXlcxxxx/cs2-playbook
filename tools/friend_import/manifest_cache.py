# -*- coding: utf-8 -*-
"""Cache（隐居之所）清单（AI 整理结果，2026-12-16）。写法同 manifest_ancient.py：每颗道具一条；
文件用「不含扩展名的文件名」引用。投法词 → 三字段见 THROW。
『创意工坊』整个文件夹不整理（用户 2026-12-16 指示），里面的点位和主收藏大量重名。
flags 只放需要用户拿主意的疑问（开头用【阵营】【落点】【起点】【配对】标类别），同一个文件夹里能并的并到第一条；
说明性信息放 note（不入疑问计数）。"""

MAP = "Cache"
MAP_KEY = "de_cache"

# 署名：这批跑图收藏来自 B站 UP 主「Ste7en卡卡」（用户 2026-12-16 告知），经朋友转发；入库时 source 记这位 UP 主
CREATOR = "Ste7en卡卡"
CREATOR_URL = "https://space.bilibili.com/2802167"   # B 站主页（用户 2026-12-17 给出，去掉了跟踪参数）
SOURCE_KIND = "video"

SKIP = ["创意工坊"]

THROW = {
    "跳投": ("lmb", "stand", "jump"), "站立扔": ("lmb", "stand", "direct"), "右跳投": ("rmb", "stand", "jump"),
    "右键跳投": ("rmb", "stand", "jump"), "蹲下右键": ("rmb", "crouch", "direct"), "蹲下右键跳投": ("rmb", "crouch", "jump"),
    "蹲下扔": ("lmb", "crouch", "direct"), "蹲下跳投": ("lmb", "crouch", "jump"),
    "前跳投": ("lmb", "w", "jump"), "双键跳投": ("both", "stand", "jump"), "双键前跳投": ("both", "w", "jump"),
    "左右键跳投": ("both", "stand", "jump"),
    "走一步扔": ("lmb", "walk-step", "direct"), "跑一步扔": ("lmb", "walk-step", "direct"), "跑两步扔": ("lmb", "walk-step", "direct"),
    "走一步跳投": ("lmb", "walk-step", "jump"), "跑一步跳投": ("lmb", "walk-step", "jump"), "跑两步跳投": ("lmb", "walk-step", "jump"),
    "跑三步跳投": ("lmb", "walk-step", "jump"),
    "跑跳投": ("lmb", "run", "jump"), "跑丢": ("lmb", "run", "direct"), "跑到最后跳投": ("lmb", "run", "jump"),
    "静步走两步跳投": ("lmb", "shift-w", "jump"),
    # Cache 用到的几种写法
    "直接扔": ("lmb", "stand", "direct"), "站立直接扔": ("lmb", "stand", "direct"), "双键直接扔": ("both", "stand", "direct"),
    "跑一步丢": ("lmb", "walk-step", "direct"),
}

ITEMS = []
_D = object()


def N(folder, name, throw, target, *, side="T", origin, o=None, typ=None, stand=None, aim=None, result=_D,
      extra=(), set=None, tags=(), flags=(), include=True, note=None, cue=None, oneline=None, click=None, move=None,
      action=None, aim_file=None, title=None, raw=None):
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


def join(*parts):
    """把几段说明拼成一条 note，空段跳过"""
    return "；".join(p for p in parts if p)


# 常用说明
YARD = "截图里的官方地名是『A厅外』（A 厅门外、T 家去中路的那片院子，和『匪厅口封A小烟』是同一个地方），所以起点记到『匪厅口』"
TRUCK = "『白车』是高速路边那辆白色卡车（截图官方地名『卡车』）"

# ───── A 区 ─────
F = "A包死点自助闪（站立扔）"
N(F, "自助闪", "站立扔", "A 包点", origin="四箱", o="A包死点", tags=["不白自己"],
  flags=["【落点】文件夹只写了站位（A 包点的死点），没写闪在哪：我按『站在死点、闪给警家来的人』记到『A 包点』，"
         "效果图里闪光是在矮箱外面的空地上爆的——请改成具体落点"],
  note="聊天栏显示出手位置是官方地名『四合院』（四箱一带），练习方 T")

F = "A区回防道具"
S = F
N(F, "叉车过点隔断烟（瞄点①）", "双键跳投", "叉车", side="CT", origin="卡车", o="卡车",
  stand="叉车过点隔断烟（站位）", aim_file="叉车过点隔断烟瞄点（双键跳投）", result="叉车过点隔断烟效果图",
  extra=["叉车过点隔断烟效果图1", "叉车过点隔断烟效果图2"], set=S, tags=["过点"],
  flags=["【阵营】聊天栏里这颗烟是练习方 T 扔的，但文件夹名是『A区回防道具』（CT 回防 A 用），按用途记 CT——请确认"],
  note="站在卡车的车斗木板上；聊天栏出手位置是官方地名『卡车』")
N(F, "叉车过点隔断烟（瞄点②）", "站立扔", "叉车", side="CT", origin="卡车", o="卡车",
  stand="叉车过点隔断烟（站位）", aim_file="叉车过点隔断烟瞄点2（站立扔，看-2y）", result="叉车过点隔断烟效果图3",
  extra=["叉车过点隔断烟效果图4"], tags=["过点"], cue="看 -2y",
  note="同一颗烟的另一种扔法：站着扔、准星压到 -2y，和瞄点①二选一；五张效果图是这颗烟在不同角度拍的，两种扔法通用")
N(F, "叉车隔断烟", "直接扔", "叉车", side="CT", origin="高速路", o="CT通道", aim_file="叉车隔断烟瞄点（直接扔）",
  result="叉车隔断烟效果图", tags=["过点"],
  flags=["【起点】聊天栏显示出手位置是官方地名『CT通道』，报点表里没有这个名字；我按『警家一侧往叉车扔』记到『高速路』——"
         "请改成你叫的位置"],
  note="和叉车过点隔断烟落在同一个地方，是另一种扔法（二选一）")
N(F, "死点火", "跳投", "A 包点", side="CT", origin="卡车", o="卡车",
  stand="叉车过点隔断烟（站位）", aim_file="死点火瞄点（跳投）", result="死点火效果图", set=S,
  note="站位图和叉车过点隔断烟共用（聊天栏显示也是在卡车扔的）；死点在 A 包点上，落点记到『A 包点』")

F = "A厅口封B一层烟（跳投）"
N(F, "封B一层烟", "跳投", "B 包点", origin="匪厅口", o="A厅口", stand="站位",
  note=join(YARD, "B一层 = B 区地面，落点记到『B 包点』"))

F = "A厅口封警中烟、烧沙袋火"
S = F
N(F, "封警中烟", "跳投", "警中", origin="匪厅口", o="A厅口", stand="站位", aim_file="烟雾弹瞄点（跳投）",
  result="烟雾弹效果图", set=S, note=YARD)
N(F, "烧沙袋火（瞄点①）", "走一步跳投", "沙袋", origin="匪厅口", o="A厅口", stand="站位",
  aim_file="沙袋火瞄点1（走一步跳投）", result="沙袋火效果图1", set=S,
  note="两种扔法二选一；按文件名编号配对（瞄点1 配效果图1、瞄点2 配效果图2）")
N(F, "烧沙袋火（瞄点②）", "前跳投", "沙袋", origin="匪厅口", o="A厅口", stand="站位",
  aim_file="沙袋火瞄点2（前跳投）", result="沙袋火效果图2")

F = "A小封A厅烟（跳投）"
N(F, "封A厅烟", "跳投", "A厅", side="CT", origin="高速路", o="A小", aim_file="瞄点（跳投）",
  flags=["【阵营】聊天栏里练习方是 T，但从高速路封 A厅 是防 T 出厅的烟，按用途记 CT——请确认"],
  note="『A小』= 高速路（警家进 A 的近路，截图官方地名 Highway）；A厅 = T 出 A 的那个大厅")

# ───── B 区 ─────
F = "B二层回防瀑布烟（站立扔）"
N(F, "回防瀑布烟（瞄点①）", "站立扔", "B 包点", side="CT", origin="B二层", o="B二层", aim_file="瞄点1",
  result="效果图1", tags=["瀑布"],
  note="聊天栏出手位置是官方地名『天堂』= B二层；两种瞄点落点略有不同，按需二选一")
N(F, "回防瀑布烟（瞄点②）", "站立扔", "B 包点", side="CT", origin="B二层", o="B二层", aim_file="瞄点2",
  result="效果图2", tags=["瀑布"])

F = "B区回防火"
N(F, "B区回防火（瞄点①）", "直接扔", "B 包点", side="CT", origin="B二层", o="B二层", aim_file="瞄点1（直接扔）",
  result="效果图2",
  note="文件夹名没写起点，聊天栏显示是官方地名『天堂』（B二层）扔的；按截图时间配对：瞄点1（43:28）配效果图2（43:30），"
       "瞄点2 配效果图1")
N(F, "B区回防火（瞄点②）", "跑一步扔", "B 包点", side="CT", origin="B二层", o="B二层", aim_file="瞄点2（跑一步扔）",
  result="效果图1")

F = "B厅丢管房死点、箱子后双烧火（站立扔）"
N(F, "丢管房死点火", "站立扔", "管房", origin="B厅", o="B厅", stand="站位1", aim_file="瞄点1", result="效果图1",
  note="聊天栏出手位置是官方地名『B厅』；完美平台录的")
N(F, "丢管房箱子后火", "站立扔", "管房", origin="B厅", o="B厅", stand="站位1", aim_file="瞄点2", result="效果图2",
  flags=["【配对】两个瞄点、两张效果图是按编号配的（①死点 ②箱子后），站位图共用——请确认"])

F = "B厅丢管房管下火（跑一步丢）"
N(F, "丢管房管下火", "跑一步丢", "管房", origin="B厅", o="B厅",
  note="管下在管房里（报点表『管房』的别名）")

F = "B连封B二层烟（蹲下跳投）"
N(F, "封B二层烟", "蹲下跳投", "B二层", origin="B连接", o="B连",
  note="截图官方地名『两厅连接』")

F = "B连封叉车、A包隔断烟"
S = F
N(F, "封叉车烟（瞄点①）", "跳投", "叉车", origin="B连接", o="B连", aim_file="叉车烟瞄点1（跳投）",
  result="叉车烟效果图1", set=S,
  note="截图官方地名『Useless』（B连靠中路那一头）；两种瞄点二选一，按编号配对")
N(F, "封叉车烟（瞄点②）", "跳投", "叉车", origin="B连接", o="B连", aim_file="叉车烟瞄点2（跳投）",
  result="叉车烟效果图2")
N(F, "封A包隔断烟", "跳投", "A 包点", origin="B连接", o="B连", aim_file="A包隔断烟瞄点（跳投）",
  result="A包隔断烟效果图", set=S)

# ───── 中路一带 ─────
F = "中路凹槽双烧火（站立扔）"
N(F, "双烧火", "站立扔", "警中", origin="凹槽", o="中路凹槽",
  flags=["【落点】文件夹没写烧哪里：效果图是墙角和矮棚之间的一块地，我先记到『警中』——请改成具体落点"],
  note="完美平台录的、没印阵营（聊天栏只有完美平台的功能提示）；站位和匪厅口是同一个院子的绿铁皮墙角")

F = "中路山下封B一层二层烟"
S = F
N(F, "封B一层烟（瞄点①）", "跳投", "B 包点", origin="匪中", o="中路山下", aim_file="一层烟瞄点（跳投）",
  result="一层烟效果图", set=S, note="聊天栏出手位置是官方地名『中路』；B一层 = B 区地面")
N(F, "封B二层烟（瞄点②）", "跳投", "B二层", origin="匪中", o="中路山下", aim_file="二层烟瞄点（跳投）",
  result="二层烟效果图", set=S)

F = "中路管下道具"
N(F, "封A包点侦查烟", "跳投", "A 包点", origin="中路", o="中路管下", aim_file="封A包点侦查烟（跳投）",
  result="A包烟效果图",
  flags=["【起点】文件夹写『中路管下』，报点表里没有这个名字（截图官方地名是『中路』）；我先记到『中路』——"
         "如果是 B 区那个管房请改（本文件夹都这样）"],
  note="聊天栏出手位置都是官方地名『中路』")
N(F, "封VIP烟", "站立直接扔", "警中", origin="中路", o="中路管下", aim_file="封VIP烟（站立直接扔）",
  result="VIP烟效果图",
  flags=["【落点】『VIP』报点表里没有：这张效果图和『A厅口封警中烟』是同一个画面（同一栋楼的门口），"
         "所以记到『警中』——如果 VIP 是别的位置请改"])
N(F, "封白车烟（瞄点①）", "跳投", "卡车", origin="中路", o="中路管下", aim_file="封白车瞄点1（跳投）",
  result="白车烟效果图1", note=join(TRUCK, "两种瞄点二选一，按编号配对"))
N(F, "封白车烟（瞄点②）", "跳投", "卡车", origin="中路", o="中路管下", aim_file="封白车瞄点2（跳投）",
  result="白车烟效果图2")
N(F, "烧沙袋火", "双键直接扔", "沙袋", origin="中路", o="中路管下", aim_file="烧沙袋火（双键直接扔）",
  result="沙袋火效果图")

F = "匪厅口封A小烟（跳投）"
N(F, "封A小烟", "跳投", "高速路", origin="匪厅口", o="匪厅口", aim_file="瞄点1", result="效果图1",
  extra=["瞄点2", "效果图2"],
  note=join("『A小』= 高速路", "两组瞄点和效果图是同一颗烟拍了两遍，二选一"))

F = "匪厅口封叉车、A包隔断烟"
N(F, "封叉车烟", "跳投", "叉车", origin="匪厅口", o="匪厅口", aim_file="叉车烟瞄点（跳投）",
  result="20260430005359_1", extra=["20260430005348_1", "20260430005227_1"],
  note="文件夹名里还有『A包隔断烟』，但图只有叉车烟这一颗的：三张带日期的图是同一颗烟的出手瞬间和两张效果图，"
       "A包隔断烟没有单独的瞄点图")

F = "匪家封山上烟（跳投）"
N(F, "封山上烟", "跳投", "山上", origin="匪家", o="匪家",
  note="聊天栏出手位置是官方地名『T家近路』（匪家出生点一带）")

F = "山上双烧火（跳投）"
N(F, "双烧火", "跳投", "匪中", side="CT", origin="山上", o="山上",
  flags=["【落点】文件夹没写烧哪里：效果图是山下墙角一扇绿门旁边，我先记到『匪中』——请改成具体落点"],
  note="聊天栏两颗燃烧瓶都是练习方 CT 在官方地名『中路』扔的")

# ───── 高速路 / 蓝门 / 警家 ─────
F = "白车封二楼叉车瀑布烟（双键跳投）"
N(F, "封二楼叉车瀑布烟", "双键跳投", "叉车二楼", side="CT", origin="卡车", o="白车", stand="站位",
  tags=["瀑布"], note=join(TRUCK, "站在车斗木板上"))

F = "蓝门外封叉车瀑布烟精细版（双键前跳投）"
N(F, "封叉车瀑布烟（精细版）", "双键前跳投", "叉车", origin="吱呀门", o="蓝门外", aim_file="瞄点（注意-3y）",
  result="效果图1", extra=["效果图2", "落点"], tags=["瀑布"], cue="注意 -3y",
  note="截图官方地名『A点大道』；『落点』那张是站在高处拍的落点位置")

F = "警家口封A厅烟（跳投）"
N(F, "封A厅烟", "跳投", "A厅", side="CT", origin="警家", o="警家口",
  note="聊天栏出手位置是官方地名『车站』（警家出生点）")

# ───── 阳光房 ─────
SUN = "练习方是 T：按『T 下包后占了阳光房、往 B 区里扔』理解（下包后用）"

F = "阳光房封二层烟（直接扔）"
N(F, "封二层烟", "直接扔", "B二层", origin="阳光房", o="阳光房", stand="站位", result="效果图1",
  extra=["效果图2", "效果图3"],
  flags=["【阵营】" + SUN + "；如果是 CT 回防用的请改"])

F = "阳光房道具"
S = F
N(F, "封一层烟", "双键前跳投", "B 包点", origin="阳光房", o="阳光房", aim_file="一层烟瞄点（双键前跳投）",
  result="一层烟效果图", set=S, flags=["【阵营】" + SUN + "；如果是 CT 回防用的请改（本文件夹都这样）"],
  note="一层 = B 区地面")
N(F, "一箱、三箱双烧火", "右键跳投", "B 包点", origin="阳光房", o="阳光房", stand="一箱、三箱双烧火（站位）",
  aim_file="一箱、三箱双烧火瞄点（右键跳投）", result="一箱、三箱双烧火效果图", set=S,
  note="一箱、三箱都在 B 包点上")
N(F, "一箱、凹槽火", "直接扔", "B 包点", origin="阳光房", o="阳光房", stand="一箱、凹槽火站位",
  aim_file="一箱、凹槽火瞄点（直接扔）", result="一箱、凹槽火效果图1", extra=["一箱、凹槽火效果图2"], set=S,
  note="这里的凹槽是 B 包点上的一个角落，不是中路那个凹槽")
N(F, "三箱火", "跳投", "B 包点", origin="阳光房", o="阳光房", aim_file="三箱火瞄点（跳投）",
  result="三箱火效果图", set=S)
N(F, "包点爆头位火（瞄点①）", "直接扔", "B 包点", origin="阳光房", o="阳光房", aim_file="包点爆头位火瞄点1（直接扔）",
  result="包点爆头位火效果图1", set=S, note="两种瞄点二选一，按编号配对")
N(F, "包点爆头位火（瞄点②）", "直接扔", "B 包点", origin="阳光房", o="阳光房", aim_file="包点爆头位火瞄点2(直接扔）",
  result="包点爆头位火效果图2")
