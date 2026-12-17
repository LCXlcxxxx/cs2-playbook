# -*- coding: utf-8 -*-
"""Anubis（阿努比斯）清单（AI 整理结果，2026-12-16）。写法同 manifest_ancient.py：每颗道具一条；
文件用「不含扩展名的文件名」引用。投法词 → 三字段见 THROW；「跑两步丢」按 走一步+直投 记（原话保留在 raw 里）。
flags 只放需要用户拿主意的疑问（开头用【阵营】【落点】【起点】【配对】标类别），同一个文件夹里能并的并到第一条；
说明性信息放 note（不入疑问计数）。
地名对照（聊天栏官方地名 → 报点表）：主屋/炸弹安放区A→A通·A包点，水渠→A 水下/CT 水下，走廊→警A小/连接，
遗址→匪中，桥→桥上，初始点/T起始点→匪家，CT起始点/CT侧上方→警家，连接渠道→黑屋，宫殿内部→B 连接，
巷道→后巷/警家，大门外→B门外，街道→旋转楼梯，隧道阶梯→隧道，狙击点→警家。"""

MAP = "Anubis"
MAP_KEY = "de_anubis"

# 署名：这批跑图收藏来自 B站 UP 主「Ste7en卡卡」（用户 2026-12-16 告知），经朋友转发；入库时 source 记这位 UP 主
CREATOR = "Ste7en卡卡"
CREATOR_URL = "https://space.bilibili.com/2802167"   # B 站主页（用户 2026-12-17 给出，去掉了跟踪参数）
SOURCE_KIND = "video"

THROW = {
    "跳投": ("lmb", "stand", "jump"), "站立扔": ("lmb", "stand", "direct"), "右跳投": ("rmb", "stand", "jump"),
    "蹲下扔": ("lmb", "crouch", "direct"), "蹲下跳投": ("lmb", "crouch", "jump"),
    "前跳投": ("lmb", "w", "jump"), "双键跳投": ("both", "stand", "jump"), "双键前跳投": ("both", "w", "jump"),
    "双键站立扔": ("both", "stand", "direct"),
    "走一步扔": ("lmb", "walk-step", "direct"), "跑一步扔": ("lmb", "walk-step", "direct"),
    "跑两步扔": ("lmb", "walk-step", "direct"), "跑两步丢": ("lmb", "walk-step", "direct"),
    "跑一步跳投": ("lmb", "walk-step", "jump"), "跑两步跳投": ("lmb", "walk-step", "jump"),
    "跑跳投": ("lmb", "run", "jump"),
    "静音走一步跳投": ("lmb", "shift-w", "jump"), "静步走两步跳投": ("lmb", "shift-w", "jump"),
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


# 常用疑问
FTX = "【阵营】截图里练习方是T扔的（官方地名走廊），但站在连接封A厅、烧A外小道都是CT防T进A的用法，按用途记CT——请确认（本文件夹都这样）"
SNIPE = ("【起点】官方地名『狙击点』报点表里没有，是警家边能直看水渠的狙击台——文件夹也写的是警家，先记到『警家』，请确认")
XHD = ("【落点】『中路下水』是下水道入口那条巷子（蓝门一带），报点表没有——先记到『匪中』，请看效果图改正（本文件夹都这样）")

# ───── A 区：主屋（A厅）一带 ─────
F = "A厅口封A连烟（跑两步跳投）"
N(F, "封A连烟", "跑两步跳投", "警A小/连接", side="T", origin="A通", o="A厅口",
  note="A厅＝主屋那条道（官方印主屋），起点记到A通；封连接拦CT从走廊回防")

F = "A厅口满封A连烟、烧石墙火（跳投）"
S = F
N(F, "满封A连烟", "跳投", "警A小/连接", side="T", origin="A通", o="A厅口", aim_file="A连烟瞄点", result="A连烟效果图",
  set=S, note="满封=烟把连接口封满")
N(F, "烧石墙火", "跳投", "警A小/连接", side="T", origin="A通", o="A厅口", aim_file="石墙火瞄点", result="石墙火效果图",
  set=S, typ="molotov", note="石墙=连接口一带CT蹲的石墙位（72号「石墙封A厅烟」那条石墙）")

F = "A厅口烧密室口火（走一步扔）"
N(F, "烧密室口火", "走一步扔", "铁门", side="T", origin="A通", o="A厅口", typ="molotov",
  flags=["【落点】『密室口』报点表里没有——从主屋口往包点烧的那间小屋门口，我猜是『铁门』那间——请看效果图改正"],
  note="截图里练习方T、站位在主屋口（官方印炸弹安放区A）")

F = "A厅口烧石墙火"
S = F
N(F, "烧石墙火（跳投）", "跳投", "警A小/连接", side="T", origin="A通", o="A厅口", aim_file="瞄点1（跳投）",
  result="效果图1", set=S, typ="molotov", note="石墙=连接口的石墙位；两种扔法落点同一片，二选一")
N(F, "烧石墙火（站立扔）", "站立扔", "警A小/连接", side="T", origin="A通", o="A厅口", aim_file="瞄点2（站立扔）",
  result="效果图2", set=S, typ="molotov", note="这张效果图没印聊天行（另一版印了T）")

F = "A厅外封A连烟（双键跳投）"
N(F, "封A连烟", "双键跳投", "警A小/连接", side="T", origin="A 水下", o="A厅外",
  note="站在水渠里扔（官方印水渠），朋友叫A厅外，起点记到A水下")

F = "A厅外烧脚手架凹槽火（双键前跳投）"
N(F, "烧脚手架凹槽火", "双键前跳投", "A外", side="T", origin="A 水下", o="A厅外", typ="molotov",
  note="烧的是A指示牌墙下垫木板的凹槽，就在A外边上")

F = "A厅封天堂警家口（跳投）"
N(F, "封天堂警家口烟", "跳投", ["A2/天堂", "警家"], side="T", origin="A通", o="A厅",
  note="一颗烟盖住天堂和警家口两个方向")

F = "A外水下烧石墙及包点非预瞄位火（走一步扔）"
N(F, "烧石墙及包点非预瞄位火", "走一步扔", ["警A小/连接", "A 包点"], side="T", origin="A 水下", o="A外水下",
  typ="molotov", note="一张火盖住石墙和包点非预瞄位两处；石墙=连接口的石墙位")

# ───── A 区：连接、跳台一带 ─────
F = "A小侧道跳台烧中门火（跳投）"
N(F, "烧中门火", "跳投", "中门", side="T", origin="跳台", o="A小侧道跳台", typ="molotov",
  note="站在跳台上（官方印T侧上方）往中门口下面烧")

F = "A小封天堂烟（跑两步跳投）"
N(F, "封天堂烟", "跑两步跳投", "A2/天堂", side="T", origin="警A小/连接", o="A小",
  note="没聊天行（没印阵营），按用途（T进A封天堂）记T")

F = "A小跳台封A连烟、烧石墙箱子火（站立扔）"
S = F
N(F, "封A连烟", "站立扔", "警A小/连接", side="T", origin="跳台", o="A小跳台", aim_file="A连烟瞄点", result="效果图",
  set=S, flags=["【配对】文件夹里只有一张『效果图』，截图里烟雾弹和燃烧瓶的聊天行都有，我配给了封A连烟这条——请扫一眼"])
N(F, "烧石墙箱子火", "站立扔", "警A小/连接", side="T", origin="跳台", o="A小跳台", aim_file="石墙箱子火瞄点",
  result=None, set=S, typ="molotov", note="石墙箱子=连接口石墙位的箱子；效果图共用（配给了上一条）")

F = "A小道fake B连烟（跳投）"
N(F, "fake B连烟", "跳投", "B 连接", side="T", origin="A 水下", o="A小道", tags=["假烟"],
  note="站在水渠里扔的（官方印水渠）；fake=假烟，骗CT以为要打B")

F = "A小道封B连烟（跳投）"
S = F
for k in (1, 2, 3):
    N(F, f"封B连烟（瞄点{'①②③'[k - 1]}）", "跳投", "B 连接", side="T", origin="跳台", o="A小道",
      aim_file=f"瞄点{k}", result=f"效果图{k}", set=S,
      note="三个瞄点是同一颗烟三个回合各拍的一版，选一个用" if k == 1 else None)

F = "A连封A厅烟（跳投）"
S = F
for k in (1, 2):
    N(F, f"封A厅烟（瞄点{'①②'[k - 1]}）", "跳投", "A通", side="CT", origin="警A小/连接", o="A连",
      aim_file=f"瞄点{k}", result=f"效果图{k}", set=S, flags=[FTX] if k == 1 else [],
      note="两个瞄点落点同一处，二选一" if k == 1 else None)

F = "A连烧A厅外火（双键站立扔）"
N(F, "烧A厅外火", "双键站立扔", "A外", side="CT", origin="警A小/连接", o="A连", stand="站位",
  flags=[FTX])

F = "A连烧A小道火（站立扔）"
N(F, "烧A小道火", "站立扔", "警A小/连接", side="CT", origin="警A小/连接", o="A连", stand="站位",
  flags=[FTX],
  note="从连接上层的窗户把火丢到下面T过来的小道上，落点和起点同属连接一带")

# ───── B 区：包点、台上 ─────
F = "B包台上封水下烟（站立扔）"
N(F, "封水下烟", "站立扔", "B 水下", side="CT", origin="B平台", o="B包台上",
  note="起点官方印B点后方；封的是B侧的水道")

F = "B包台子补黑屋外烟（双键跳投）"
N(F, "补黑屋外烟", "双键跳投", "黑屋", side="CT", origin="B平台", o="B包台子", tags=["补烟"],
  note="烟落在黑屋口外一带，拦T从水道过来")

F = "B包台子补黑屋烟（站立扔）"
N(F, "补黑屋烟", "站立扔", "黑屋", side="T", origin="B平台", o="B包台子", tags=["补烟"],
  note="下包后从台上补黑屋的烟（拦CT从水道回防）；截图里练习方是T")

F = "B外封B包点台上烟"
S = F
N(F, "封B包点台上烟（跳投）", "跳投", "B平台", side="T", origin="B门外", o="B外", aim_file="瞄点1（跳投）",
  result="效果图1", set=S)
N(F, "封B包点台上烟（跑一步跳投）", "跑一步跳投", "B平台", side="T", origin="B门外", o="B外",
  aim_file="瞄点2（跑一步跳投）", result="效果图2", set=S, note="两种扔法落点同一处，二选一" )

F = "B外封B连烟"
S = F
N(F, "封B连烟（站立扔）", "站立扔", "B 连接", side="T", origin="B门外", o="B外", aim_file="瞄点1（站立扔）",
  result="效果图1", set=S)
N(F, "封B连烟（双键跳投）", "双键跳投", "B 连接", side="T", origin="B门外", o="B外", aim_file="瞄点2（双键跳投）",
  result="效果图2", set=S, note="两种扔法落点同一处，二选一")

F = "B外封B门可混烟（站立扔）"
N(F, "封B门可混烟", "站立扔", "B门", side="T", origin="B门外", o="B外", tags=["可混"],
  note="烟封在大门口，可以借着烟混进门")

F = "B外封小黑屋烟（站立扔）"
N(F, "封小黑屋烟", "站立扔", "黑屋", side="T", origin="B门外", o="B外")

F = "B外烧一柱火（跳投）"
N(F, "烧一柱火", "跳投", "一柱", side="T", origin="B门外", o="B外", typ="molotov")

F = "B外烧包点火"
S = F
N(F, "烧包点火（瞄点①）", "跑一步跳投", "B 包点", side="T", origin="B门外", o="B外",
  aim_file="瞄点1(跑一步跳投）", result="效果图1", set=S, typ="molotov")
N(F, "烧包点火（瞄点②）", "跳投", "B 包点", side="T", origin="B门外", o="B外", aim_file="瞄点2",
  result="效果图2", stand="站位2", set=S, typ="molotov",
  note="瞄点②没标扔法，我按跳投记；站位2配给这条；两种扔法落点同一片，二选一")

F = "B外烧黑屋火（跳投）"
N(F, "烧黑屋火", "跳投", "黑屋", side="T", origin="B门外", o="B外", typ="molotov", stand="站位")

F = "B外烧黑屋里火（跳投）"
N(F, "烧黑屋里火", "跳投", "黑屋", side="T", origin="B门外", o="B外", typ="molotov", stand="站位",
  note="比「B外烧黑屋火」扔得更进屋里，两条近似留一条也行")

F = "B连烧包点台上火（走一步扔）"
N(F, "烧包点台上火", "走一步扔", "B平台", side="CT", origin="B 连接", o="B连", typ="molotov",
  note="起点官方印宫殿内部（B连接那间）；从连接烧台上清T")

F = "B门反弹一柱火、三角位火（跑两步扔）"
S = F
N(F, "反弹一柱火", "跑两步扔", "一柱", side="CT", origin="B 连接", o="B门", aim_file="一柱火瞄点",
  result="一柱火效果图", set=S, typ="molotov", tags=["反弹"],
  flags=["【起点】文件夹叫B门，截图里练习方印的却是宫殿内部/炸弹安放区B（反弹着扔）——起点先记到『B 连接』，请看瞄点图改正"],
  note="反弹=先砸墙再弹到一柱上")
N(F, "三角位火", "跑两步扔", "凹槽", side="CT", origin="后巷/警家", o="B门", aim_file="三角位火瞄点",
  result="三角位火效果图", set=S, typ="molotov",
  flags=["【落点】『三角位』是B门里侧墙角的三角死角，报点表没有——先记到『凹槽』，请看效果图改正"],
  note="起点官方印巷道（=警家往B的通道）")

F = "CT封黑屋回防烟（前跳投）"
N(F, "封黑屋回防烟", "前跳投", "黑屋", side="CT", origin="警家", o="警家狙击点", stand="站位",
  flags=["【阵营】文件夹写CT回防烟，截图里练习方却是T——按用途记CT——请确认", SNIPE],
  note="回防时先封黑屋再进点")

F = "一柱烧B外贴墙火（站立扔）"
N(F, "烧B外贴墙火", "站立扔", "B门外", side="CT", origin="一柱", o="一柱", typ="molotov",
  note="从包点里的一柱烧门外贴墙进来的T；截图练习方是CT（官方印炸弹安放区B）")

# ───── 中路一带 ─────
F = "中路封警家B连烟"
S = F
N(F, "中门右侧封B连瀑布烟", "双键前跳投", "B 连接", side="T", origin="中门", o="中路",
  aim_file="中门右侧封B连瀑布烟瞄点（双键前跳投）", result="中门右侧封B连瀑布烟效果图", set=S, tags=["瀑布"])
N(F, "中门左侧封B连瀑布烟（瞄点①）", "双键前跳投", "B 连接", side="T", origin="中门", o="中路",
  aim_file="中门左侧封B连瀑布烟瞄点1（双键前跳投）", result="中门左侧封B连瀑布烟效果图1", set=S, tags=["瀑布"],
  note="完美平台录的、没印阵营（练习服显示飞行8.6秒、反弹6次）")
N(F, "中门左侧封B连瀑布烟（瞄点②）", "跳投", "B 连接", side="T", origin="中门", o="中路",
  aim_file="中门左侧封B连瀑布烟瞄点2（跳投）", result="中门左侧封B连瀑布烟效果图2", set=S, tags=["瀑布"],
  flags=["【阵营】这版截图练习方是CT、其余是T；都是T拿中门时封连接的瀑布烟，按用途记T——请确认"],
  note="左右两个位置同一用途；左侧两种扔法二选一")

F = "中路烧中门凹槽火（跳投）"
N(F, "烧中门凹槽火", "跳投", "中门", side="T", origin="桥上", o="中路", typ="molotov", stand="站位", result=None,
  flags=["【起点】截图里没印官方地名，站位在桥头摆桌子的那间（和38号「匪中封警中烟」一带）——先记到『桥上』，请扫一眼站位图确认"],
  note="没有效果图（只有瞄点和站位）；凹槽=中门下的凹槽")

F = "中门凹槽火（前跳投）"
N(F, "烧中门凹槽火", "前跳投", "中门", side="T", origin="中门", o="中门", typ="molotov",
  note="站在门上往门下的凹槽里烧（5E显示飞行2.0秒、反弹1次）；没印阵营，按用途记T")

F = "中门封天堂烟（蹲下跳投）"
N(F, "封天堂烟", "蹲下跳投", "A2/天堂", side="T", origin="中门", o="中门",
  note="没聊天行（没印阵营），按用途（T拿中门后封天堂）记T")

F = "中门无声下水（静音走）"
N(F, "中门无声下水（走位路线，非道具）", "站立扔", "中门", side="T", origin="中门", o="中门",
  stand="站位", result=None, include=False, raw="静音走",
  note="这不是道具，是静音下水的走位路线（瞄点+站位两张图）；默认不导，想保留请勾上")

F = "匪中封B连烟（跳投）"
N(F, "封B连烟", "跳投", "B 连接", side="T", origin="桥上", o="匪中", stand="站位",
  note="官方印的叫桥（站在桥上扔）")

F = "匪中封警中烟、被封烟情况下烧凹槽火"
S = F
N(F, "封警中烟", "站立扔", "警中", side="T", origin="桥上", o="匪中", aim_file="警中烟瞄点（站立扔）",
  result="警中烟效果图", set=S)
N(F, "被封烟烧凹槽火", "前跳投", "中门", side="T", origin="桥上", o="匪中", typ="molotov",
  aim_file="凹槽火瞄点（准心不动一动到桌子前）", result="凹槽火效果图（前跳投）",
  stand="凹槽火站位（左边桌子上东西边缘并上桌）", set=S,
  flags=["【落点】『被封烟情况下烧凹槽火』的凹槽在哪吃不准：瞄点写「准心不动一动到桌子前」，我猜是中门下的凹槽（和33/34号那两颗一样）——先记到『中门』，请看图改正"])

F = "匪出口封黑屋深烟（跳投）"
N(F, "封黑屋深烟", "跳投", "黑屋", side="T", origin="匪中", o="匪出口", stand="站位",
  note="匪口/匪出口/匪家出口都是官方『遗址』那块，起点记到匪中；烟落得很深，盖到黑屋里侧")

F = "匪出口快速烧进黑屋火（跑跳投）"
N(F, "快速烧进黑屋火", "跑跳投", "黑屋", side="T", origin="匪中", o="匪出口", typ="molotov",
  extra=["跑至阴影处跳投"], tags=["快速"],
  note="跑到阴影处再跳投（那张图是起跳位置）")

F = "匪口封B连烟（前跳投）"
S = F
N(F, "封B连烟（瞄点①）", "前跳投", "B 连接", side="T", origin="匪中", o="匪口", aim_file="瞄点1", result="效果图1", set=S)
N(F, "封B连烟（瞄点②）", "前跳投", "B 连接", side="T", origin="匪中", o="匪口", aim_file="瞄点2", result="效果图2",
  set=S, note="两个瞄点同一颗烟，二选一")
N(F, "封中路烟（站立扔变式）", "站立扔", "中门", side="T", origin="匪中", o="匪口",
  aim_file="瞄点上移鼠标站立扔为中路烟", result=None,
  note="瞄点上移、改站立扔就变成封中路的烟（朋友原话写在文件名里）；落点记到中门")

F = "匪口广告牌封A连、B连深烟"
S = F
N(F, "封A连深烟", "跳投", "警A小/连接", side="T", origin="匪中", o="匪口广告牌", aim_file="A连烟瞄点（跳投）",
  result="效果图", set=S,
  flags=["【配对】两张瞄点共用一张『效果图』（截图里烟还在半空），我配给了封A连深烟这条——也可能属于B连那颗，请扫一眼"])
N(F, "封B连深烟", "前跳投", "B 连接", side="T", origin="匪中", o="匪口广告牌", aim_file="B连烟瞄点（前跳投）",
  result=None, set=S, note="站在广告牌上往两个连接扔深烟；效果图共用（配给了上一条）")

F = "匪口第二时间封中路烟（站立扔）"
N(F, "封中路烟（第二时间）", "站立扔", "中门", side="T", origin="匪中", o="匪口",
  note="第二时间=等CT的先手烟散了再补一颗")

# ───── 匪家一带 ─────
F = "匪家一点四封（蹲下跳投）"
S = F
N(F, "封B包台上烟", "蹲下跳投", "B平台", side="T", origin="匪家", o="匪家", aim_file="B包台上烟瞄点",
  result="B包台上烟效果图", set=S,
  note="一点四封=站在出生位一点封四路烟（台上/连接/警家包点/黑屋），官方印初始点")
N(F, "封B连烟（瞄点①）", "蹲下跳投", "B 连接", side="T", origin="匪家", o="匪家", aim_file="B连烟瞄点1",
  result="B连烟效果图1", set=S)
N(F, "封B连烟（瞄点②）", "蹲下跳投", "B 连接", side="T", origin="匪家", o="匪家", aim_file="B连烟瞄点2",
  result="B连烟效果图", set=S, note="两个瞄点是两个回合各拍的一版，二选一")
N(F, "封警家包点烟", "蹲下跳投", "警家", side="T", origin="匪家", o="匪家", aim_file="警家包点烟瞄点",
  result="警家报点烟效果图", set=S,
  note="朋友叫「警家包点烟/警家报点烟」，烟挡在警家往包点看的路上，落点记到警家")
N(F, "封黑屋烟", "蹲下跳投", "黑屋", side="T", origin="匪家", o="匪家", aim_file="黑屋烟瞄点",
  result="黑屋烟效果图", set=S)

F = "匪家出口B连、B包隔断烟、B包台子烟（跳投）"
S = F
N(F, "封B连烟", "跳投", "B 连接", side="T", origin="匪中", o="匪家出口", aim_file="B连烟瞄点", result="B连烟效果图", set=S)
N(F, "封B包隔断烟", "跳投", "B 包点", side="T", origin="匪中", o="匪家出口", aim_file="B包隔断烟瞄点",
  result="B包隔断烟效果图", set=S, note="隔断烟=把包点和回防路线隔开的烟")
N(F, "封B包台子烟", "跳投", "B平台", side="T", origin="匪中", o="匪家出口", aim_file="B包台子烟瞄点",
  result="B包台子烟效果图", set=S)

F = "匪家出口封A连烟（跳投）"
S = F
N(F, "封A连烟（瞄点①）", "跳投", "警A小/连接", side="T", origin="匪中", o="匪家出口", aim_file="瞄点1", result="效果图1",
  set=S,
  flags=["【配对】三个瞄点按编号各配一张效果图（都扔进连接的窗户），单独一张『站位2』我配给了瞄点②——请扫一眼"],
  note="三个瞄点是同一颗烟三个回合各拍的一版，选一个用")
N(F, "封A连烟（瞄点②）", "跳投", "警A小/连接", side="T", origin="匪中", o="匪家出口", aim_file="瞄点2", result="效果图2",
  stand="站位2", set=S)
N(F, "封A连烟（瞄点③）", "跳投", "警A小/连接", side="T", origin="匪中", o="匪家出口", aim_file="瞄点3", result="效果图3",
  set=S)

F = "匪家出生位快速黑屋烟（跳投）"
N(F, "快速黑屋烟", "跳投", "黑屋", side="T", origin="匪家", o="匪家出生位", tags=["快速"],
  note="完美平台录的、没印阵营（练习服显示飞行8.5秒、反弹6次）；和52号「匪家封黑屋烟」近似，二选一")

F = "匪家口封B门延伸烟（跳投）"
N(F, "封B门延伸烟", "跳投", "B门", side="T", origin="匪中", o="匪家口",
  note="起点官方印遗址；「延伸」=烟盖过B门往外延伸的那段（拦水道方向）")

F = "匪家右出口封B连烟（跑一步跳投）"
N(F, "封B连烟", "跑一步跳投", "B 连接", side="T", origin="匪中", o="匪家右出口", stand="站位",
  note="没聊天行（没印阵营），按同系列「匪家出口＝遗址」记到匪中")

F = "匪家封B台上烟（跑两步跳投）"
N(F, "封B台上烟", "跑两步跳投", "B平台", side="T", origin="匪家", o="匪家",
  note="台上=B包点的平台（记到B平台）")

F = "匪家封中路下水烟（跳投）"
S = F
N(F, "封中路下水烟（瞄点①）", "跳投", "匪中", side="T", origin="匪家", o="匪家", aim_file="瞄点1",
  result="瞄点1效果图", set=S, flags=[XHD])
N(F, "封中路下水烟（瞄点②）", "跳投", "匪中", side="T", origin="匪家", o="匪家", aim_file="瞄点2",
  result="瞄点2效果图", set=S, note="两版瞄点二选一")

F = "匪家封黑屋烟（跳投）"
N(F, "封黑屋烟", "跳投", "黑屋", side="T", origin="匪家", o="匪家",
  note="没聊天行（没印阵营）；和47号「匪家出生位快速黑屋烟」近似，二选一")

F = "新中门火（前跳投）"
N(F, "新中门火", "前跳投", "中门", side="T", origin="桥上", o="桥", typ="molotov",
  note="官方印的叫桥（站在桥上扔）；和「中门凹槽火」同类，朋友标了「新」")

F = "新版A厅口水下封天堂烟、烧包点火"
S = F
N(F, "封天堂烟", "跳投", "A2/天堂", side="T", origin="A 水下", o="A厅口水下", aim_file="天堂烟瞄点（跳投）",
  result=None, stand="站位", set=S,
  note="站在水渠里扔（官方印水渠）；没单独的效果图（共用下面那张，站位图配给了这条）")
N(F, "烧包点火", "前跳投", "A 包点", side="T", origin="A 水下", o="A厅口水下", aim_file="包点火瞄点（前跳投）",
  result="效果图", set=S, typ="molotov", note="效果图里火烧在A包点地上（和天堂烟一张截图里拍的）")

F = "新版A厅口水下封天堂烟、烧石墙箱子火"
S = F
N(F, "封天堂烟", "前跳投", "A2/天堂", side="T", origin="A 水下", o="A厅口水下", aim_file="天堂烟瞄点（前跳投）",
  result="天堂烟效果图", set=S, note="站在水渠里扔（官方印水渠）")
N(F, "烧石墙新箱火（瞄点①·前跳投）", "前跳投", "警A小/连接", side="T", origin="A 水下", o="A厅口水下",
  aim_file="石墙新箱火瞄点1（前跳投）", result="石墙新箱火效果图1", set=S, typ="molotov",
  note="石墙新箱=A外边上石墙位的新箱子（CT蹲点）；三种扔法各一版任选，对点=对照瞄点")
N(F, "烧石墙新箱火（瞄点②·跳投）", "跳投", "警A小/连接", side="T", origin="A 水下", o="A厅口水下",
  aim_file="石墙新箱火瞄点2（跳投）", result="石墙新箱火效果图2", extra=["石墙新箱火对点2"], set=S, typ="molotov")
N(F, "烧石墙新箱火（瞄点③·站立扔）", "站立扔", "警A小/连接", side="T", origin="A 水下", o="A厅口水下",
  aim_file="石墙新箱火瞄点3（站立扔）", result="石墙新箱火效果图3", extra=["石墙新箱火对点3"], set=S, typ="molotov")

F = "匪家快封B连烟（跳投）"
N(F, "快封B连烟", "跳投", "B 连接", side="T", origin="匪家", o="匪家", tags=["快速"],
  flags=["【阵营】截图里练习方是CT（官方地名T起始点），快封连接是T拿中路的烟，按用途记T——请确认"])

# ───── A外反清、天堂一带 ─────
F = "反清A厅外火（站立扔）"
S = F
N(F, "烧A厅外火（瞄点①·CT从走廊扔）", "站立扔", "A外", side="CT", origin="警A小/连接", o="走廊",
  aim_file="瞄点2.jpg", result="效果图2.jpg", typ="molotov",
  note="截图官方地名『走廊』，记到『警A小/连接』；从走廊的窗口往 A外水塘里烧")
N(F, "烧A厅外火（瞄点②·T从包点反清）", "站立扔", "A外", side="T", origin="A 包点", o="A包点", aim_file="瞄点2.png",
  result="效果图2.png", stand="站位1", set=S, typ="molotov",
  flags=["【配对】单独一张『站位1』我配给了这条（和瞄点2.png 同一角）——请扫一眼",
         "【阵营】这版截图练习方是T、站在包点往A外烧（清A外蹲的CT），我照截图记了T——请确认"])
N(F, "烧A厅外火（瞄点③·CT从包点反清）", "站立扔", "A外", side="CT", origin="A 包点", o="A包点", aim_file="瞄点3",
  result="效果图3", set=S, typ="molotov",
  note="三张效果图都烧在A外的水塘一带；瞄点①是 CT 从走廊扔的另一版，瞄点②③是从包点扔的")

F = "天堂烧柱子火（站立扔）"
N(F, "烧柱子火", "站立扔", "喷泉/圆柱", side="CT", origin="隧道", o="天堂", typ="molotov",
  flags=["【阵营】截图里练习方是T（官方地名隧道阶梯），但从天堂阶梯烧包点柱子是CT清T的火，按用途记CT——请确认"],
  note="起点官方印隧道阶梯（天堂那边的楼梯），记到『隧道』；柱子=A包点的圆柱（喷泉/圆柱）")

F = "密室封A厅烟、烧柱子火（蹲下扔）"
S = F
N(F, "封A厅烟", "蹲下扔", "A通", side="CT", origin="隧道", o="密室", aim_file="A厅烟瞄点", result="A厅烟效果图",
  stand="站位", set=S,
  flags=["【阵营】截图里练习方是T（官方地名隧道阶梯），但从密室封A厅、烧柱子都是CT守A的用法，按用途记CT——请确认（本文件夹都这样）"],
  note="朋友叫『密室』，官方印的是隧道阶梯，起点记到『隧道』；站位图配给了这条")
N(F, "烧柱子火", "蹲下扔", "喷泉/圆柱", side="CT", origin="隧道", o="密室", aim_file="柱子火瞄点",
  result="柱子火效果图", set=S, typ="molotov")

# ───── B 区：黑屋（连接渠道）一带 ─────
F = "小黑屋烧B包点后火（站立扔）"
N(F, "烧B包点后火", "站立扔", "B 包点", side="T", origin="黑屋", o="小黑屋", typ="molotov",
  note="起点官方印连接渠道（=黑屋）；烧包点后方CT蹲的位置")

F = "小黑屋自助瞬爆闪"
S = F
N(F, "B包点自助闪", "站立扔", "B 包点", side="T", origin="黑屋", o="小黑屋", typ="flash",
  aim_file="B包点自助闪瞄点", result="B包点自助闪效果图", set=S, tags=["瞬爆"],
  note="出黑屋进包点时给自己弹的瞬爆闪（截图练习方T）")
N(F, "自助闪（屋里）", "站立扔", "黑屋", side="T", origin="黑屋", o="小黑屋", typ="flash",
  aim_file="瞄点", result="效果图", stand="站位", set=S, tags=["瞬爆"],
  note="在黑屋里给自己弹的")

F = "小黑屋被封烟烧包点火（站立扔）"
N(F, "被封烟烧包点火", "站立扔", "B 包点", side="T", origin="黑屋", o="小黑屋", typ="molotov",
  aim_file="对点", result="效果图", stand="站位",
  note="黑屋被CT封了烟时往包点火里烧（下包后烧点位）；截图练习方T、官方印水渠（黑屋边上）")

F = "新黑屋道具"
S = F
N(F, "B包台上封黑屋口烟", "站立扔", "黑屋", side="CT", origin="B平台", o="B包台上",
  aim_file="B包台上封黑屋口烟（站立扔瞄点）", result="B包台上封黑屋口烟（效果图）", set=S,
  note="文件夹叫「新黑屋道具」，按截图起点都在黑屋（官方连接渠道）/B台上一带；起点官方印B点后方")
N(F, "烧B包台上死点火（瞄点①·站立扔·CT版）", "站立扔", "B平台", side="CT", origin="黑屋", o="黑屋",
  aim_file="烧B包台上死点火瞄点1（站立扔）", result="烧B包台上死点火效果图1", set=S, typ="molotov",
  note="从黑屋往台上死点烧（CT回防先烧再进）；截图练习方CT（燃烧弹）")
N(F, "烧B包台上死点火（瞄点②·跳投·T版）", "跳投", "B平台", side="T", origin="黑屋", o="黑屋",
  aim_file="烧B包台上死点火瞄点2（跳投）", result="烧B包台上死点火效果图2", set=S, typ="molotov",
  note="同一处死点CT/T两边都练过（CT回防烧点/T下包后烧点位）；截图练习方T（燃烧瓶）；台上死点=B平台上包点边的死角")
N(F, "警火烧死点", "跳投", "死点", side="CT", origin="黑屋", o="黑屋", aim_file="警火烧死点瞄点（跳投）",
  result="警火烧死点效果图", set=S, typ="molotov", note="警火=CT的火（回防烧死点）")
N(F, "黑屋封B连烟", "蹲下跳投", "B 连接", side="T", origin="黑屋", o="黑屋",
  aim_file="黑屋封B连烟（蹲下跳投）", result="黑屋封B连烟效果图", set=S,
  note="下包后从黑屋封连接（拦CT回防）")

F = "黑屋丢B包台子火（跑一步跳投）"
N(F, "丢B包台子火", "跑一步跳投", "B平台", side="CT", origin="黑屋", o="黑屋", typ="molotov",
  note="从黑屋往台子上烧（回防清台上）；截图练习方CT（燃烧弹）")

F = "黑屋外封B连、警家通道烟（跳投）"
S = F
N(F, "封B连烟", "跳投", "B 连接", side="T", origin="黑屋", o="黑屋外", aim_file="瞄点封B连", result="B连烟效果图",
  stand="站位", set=S,
  flags=["【阵营】截图里练习方CT、T混着（官方地名水渠）；从黑屋外封B连和警家通道是断CT回防路的烟，按用途记T——请确认（本文件夹都这样）"],
  note="站在水渠边（黑屋外，官方印水渠）")
N(F, "封警家通道烟", "跳投", "后巷/警家", side="T", origin="黑屋", o="黑屋外", aim_file="瞄点封警家通道",
  result="警家通道烟效果图", set=S, note="警家通道=巷道（CT回防B的路），落点记到后巷/警家")
N(F, "靠墙封B连烟", "跳投", "B 连接", side="T", origin="黑屋", o="黑屋外", aim_file="靠墙封B连烟瞄点（跳投）",
  result="靠墙封B连烟效果图", set=S, note="靠墙站位版，和第一条封B连烟二选一")

# ───── 楼梯（街道）一带 ─────
F = "楼梯封A厅过点烟（前跳投）"
N(F, "封A厅过点烟", "前跳投", "A通", side="T", origin="旋转楼梯", o="楼梯",
  note="起点官方印街道（楼梯那块），记到旋转楼梯；「过点烟」我理解成让队友能安全过点的烟")

F = "楼梯封A厅防侦查烟（跳投）"
N(F, "封A厅防侦查烟", "跳投", "A通", side="T", origin="旋转楼梯", o="楼梯",
  note="防侦查=不让CT从A厅peek侦查")

F = "楼梯封B连烟（跳投）"
N(F, "封B连烟", "跳投", "B 连接", side="T", origin="旋转楼梯", o="楼梯")

F = "楼梯水下封警家、B连烟（跳投）"
S = F
N(F, "封警家烟", "跳投", "警家", side="T", origin="CT 水下", o="楼梯水下", aim_file="警家烟瞄点",
  result="警家烟效果图", set=S,
  note="站在楼梯边的水里扔（官方印水渠），起点记到CT水下——如有误请改")
N(F, "封B连烟", "跳投", "B 连接", side="T", origin="CT 水下", o="楼梯水下", aim_file="B连烟瞄点",
  result="B连烟效果图", set=S)

F = "楼梯烧中门凹槽火"
S = F
N(F, "烧中门凹槽火（瞄点①·跳投）", "跳投", "中门", side="T", origin="跳台", o="楼梯", aim_file="瞄点1（跳投）",
  result="效果图1", set=S, typ="molotov",
  note="三个位置都能烧中门凹槽，各拍了一版，选顺手的用；这版从T侧上方（跳台）扔")
N(F, "烧中门凹槽火（瞄点②·跑两步扔）", "跑两步扔", "中门", side="T", origin="警A小/连接", o="楼梯",
  aim_file="瞄点2（跑两步扔）", result="效果图2", set=S, typ="molotov", note="这版从走廊扔")
N(F, "烧中门凹槽火（瞄点③·跑一步跳投）", "跑一步跳投", "中门", side="T", origin="旋转楼梯", o="楼梯",
  aim_file="瞄点3（跑一步跳投）", result="效果图3", set=S, typ="molotov", note="这版从街道（楼梯）扔")

F = "楼梯烧中门火、封A连烟"
S = F
N(F, "烧中门火", "前跳投", "中门", side="T", origin="旋转楼梯", o="楼梯", aim_file="中门火瞄点（前跳投）",
  result="中门火效果图", set=S, typ="molotov")
N(F, "封A连烟", "跳投", "警A小/连接", side="T", origin="旋转楼梯", o="楼梯", aim_file="A连烟瞄点（跳投）",
  result="A连烟效果图", set=S)

F = "新版炸楼梯雷（跑两步丢）"
S = F
N(F, "炸楼梯雷（瞄点①）", "跑两步丢", "旋转楼梯", side="T", origin="A 水下", o="水渠", aim_file="瞄点1",
  result="效果图1", set=S, typ="he",
  flags=["【起点】官方地名印『水渠』——从瞄点看是在水道里隔着门炸楼梯，起点记到『A 水下』——请看瞄点确认（本文件夹都这样）"],
  note="没印阵营，按用途（炸CT守的楼梯）记T；「新版」是相对旧版说的（旧版没拍）")
N(F, "炸楼梯雷（瞄点②）", "跑两步丢", "旋转楼梯", side="T", origin="A 水下", o="水渠", aim_file="瞄点2",
  result="效果图2", set=S, typ="he", note="两个瞄点二选一")

# ───── CT 一侧 ─────
F = "炸A外箱后雷（跳投）"
N(F, "炸A外箱后雷", "跳投", "A外", side="CT", origin="警A小/连接", o="走廊", typ="he", stand="站位", result=None,
  note="从连接的走廊往A外箱子后面炸雷（清蹲的T）；截图练习方CT（官方印走廊）")

F = "石墙封A厅烟（站立扔）"
N(F, "封A厅烟", "站立扔", "A通", side="CT", origin="警A小/连接", o="石墙",
  flags=["【阵营】截图里练习方是T（官方地名走廊），但石墙封A厅是CT防T进A的烟，按用途记CT——请确认"],
  note="石墙=连接口的石墙位（官方印走廊）")

F = "警家回防B区道具"
S = F
N(F, "烧B台上火", "跳投", "B平台", side="CT", origin="后巷/警家", o="警家通道", aim_file="B台上火瞄点（跳投）",
  result="太上火效果图", set=S, typ="molotov",
  flags=["【阵营】文件夹写警家回防，截图里练习方是T（官方地名巷道）——按用途记CT——请确认（本文件夹都这样）",
         "【配对】「B台上火」的瞄点叫『B台上火瞄点』、效果图却叫『太上火效果图』（太上≈台上），我配成了一条——请扫一眼"],
  note="起点官方印巷道（=警家往B的后巷通道），记到后巷/警家")
N(F, "封B门烟", "站立扔", "B门", side="CT", origin="后巷/警家", o="警家通道", aim_file="B门烟瞄点（站立扔）",
  result="B门烟效果图", set=S)
N(F, "烧黑屋火", "跑一步扔", "黑屋", side="CT", origin="后巷/警家", o="警家通道", aim_file="黑屋火瞄点（跑一步扔）",
  result="黑屋火效果图", set=S, typ="molotov")

F = "警家回防烧B包台上死点火（跳投）"
N(F, "烧B包台上死点火", "跳投", "B平台", side="CT", origin="后巷/警家", o="警家通道", typ="molotov",
  flags=["【阵营】截图里练习方是T（官方地名巷道），按回防用途记CT——请确认"],
  note="台上死点=B平台上包点边的死角")

F = "警家封A厅外烟（跳投）"
N(F, "封A厅外烟", "跳投", "A外", side="CT", origin="警家", o="警家",
  note="截图练习方是CT（官方印CT侧上方）")

F = "警家封A厅烟（前跳投）"
S = F
N(F, "封A厅烟（站位①）", "前跳投", "A通", side="CT", origin="警家", o="警家", aim_file="瞄点1", result="效果图1",
  stand="站位1", set=S,
  flags=["【阵营】截图里练习方是T（官方地名CT起始点），警家封A厅是CT防T的烟，按用途记CT——请确认（本文件夹都这样）"])
N(F, "封A厅烟（站位②）", "前跳投", "A通", side="CT", origin="警家", o="警家", aim_file="瞄点2", result="效果图2",
  stand="站位2", set=S, note="两个站位两颗烟落点一样，二选一")

F = "警家封A小跳台"
S = F
N(F, "封A小跳台烟（瞄点①·前跳投）", "前跳投", "跳台", side="CT", origin="警家", o="警家",
  aim_file="瞄点1（前跳投）", result="瞄点1效果图", set=S, note="没聊天行（没印阵营）")
N(F, "封A小跳台烟（瞄点②·静音走一步跳投）", "静音走一步跳投", "跳台", side="CT", origin="警家", o="警家",
  aim_file="瞄点2（静音走一步跳投）", result="瞄点2效果图", set=S,
  flags=["【阵营】这版截图练习方是T（官方地名CT侧上方），封A小跳台是CT防T的烟，按用途记CT——请确认"],
  note="静音走一步=Shift+W一步再跳投")

F = "警家封中路水下瀑布烟（跳投）"
N(F, "封中路水下瀑布烟", "跳投", "CT 水下", side="CT", origin="警家", o="警家", tags=["瀑布"],
  flags=[SNIPE],
  note="烟盖在脚下的水道上（落点记到CT水下）；截图练习方CT；和80号「警家封水下烟」近似")

F = "警家封楼梯快烟"
N(F, "封楼梯快烟", "跳投", "旋转楼梯", side="CT", origin="警家", o="警家", aim_file="瞄点1（跳投）",
  extra=["瞄点2（跳投）", "瞄点3（跳投）", "瞄点4（跳投或前跳投）"], result="效果图", tags=["快速"],
  note="四张瞄点共用一张效果图，按自己站的位置选一张瞄点扔；第④张也可用前跳投；完美平台录的、没印阵营（飞行3.5–6.7秒、反弹5–7次）")

F = "警家封水下烟"
S = F
N(F, "封水下烟（蹲下跳投）", "蹲下跳投", "CT 水下", side="CT", origin="警家", o="警家",
  aim_file="瞄点1（蹲下跳投）", result="效果图1", stand="站位1", set=S,
  flags=["【阵营】这版截图练习方是T（官方地名CT侧上方），按CT守水道的用途记CT——请确认"])
N(F, "封水下烟（跳投）", "跳投", "CT 水下", side="CT", origin="警家", o="警家",
  aim_file="瞄点2（跳投）", result="效果图2", stand="站位2", set=S,
  note="烟盖在CT一侧的水道上（落点记到CT水下）；起点官方印CT侧上方；两种扔法二选一")

F = "警家快速封A厅烟（跳投）"
N(F, "快速封A厅烟", "跳投", "A通", side="CT", origin="警家", o="警家", tags=["快速"],
  flags=["【阵营】截图里练习方是T（官方地名CT侧上方），按CT防A厅的用途记CT——请确认"])

F = "警家通道回防黑屋烟（站立扔）"
N(F, "回防黑屋烟", "站立扔", "黑屋", side="CT", origin="后巷/警家", o="警家通道",
  flags=["【阵营】截图里练习方是T（官方地名巷道），按回防用途记CT——请确认"],
  note="起点官方印巷道（警家往B的通道）")
