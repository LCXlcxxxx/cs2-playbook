# -*- coding: utf-8 -*-
"""Vertigo（殒命大厦）清单（AI 整理结果，2026-12-16）。写法同 manifest_ancient.py：每颗道具一条；
文件用「不含扩展名的文件名」引用。投法词 → 三字段见 THROW。
flags 只放需要用户拿主意的疑问（开头用【阵营】【落点】【起点】【配对】标类别），同一个文件夹里能并的并到第一条；
说明性信息放 note（不入疑问计数）。

本图官方雷达地名对照（截图里看到的，供朋友核对）：
T起始点=匪家、CT起始点=警家、炸弹安放区 A/B=A/B 包点、A 点斜坡=A 包点东边的长坡（大坡）、
A 坑=B 包点边的楼梯井（朋友叫「B下」）、侧部=A小、A 点后方=狙位、B 点后方=警家靠 B 一侧、隧道=长廊/连接一带。"""

MAP = "Vertigo"
MAP_KEY = "de_vertigo"

# 署名：这批跑图收藏来自 B站 UP 主「Ste7en卡卡」（用户 2026-12-16 告知），经朋友转发；入库时 source 记这位 UP 主
CREATOR = "Ste7en卡卡"
CREATOR_URL = "https://space.bilibili.com/2802167"   # B 站主页（用户 2026-12-17 给出，去掉了跟踪参数）
SOURCE_KIND = "video"

THROW = {
    "跳投": ("lmb", "stand", "jump"), "站立扔": ("lmb", "stand", "direct"), "右跳投": ("rmb", "stand", "jump"),
    "右键跳投": ("rmb", "stand", "jump"), "蹲下右键": ("rmb", "crouch", "direct"), "蹲下右键跳投": ("rmb", "crouch", "jump"),
    "蹲下扔": ("lmb", "crouch", "direct"), "蹲下跳投": ("lmb", "crouch", "jump"),
    "前跳投": ("lmb", "w", "jump"), "双键跳投": ("both", "stand", "jump"), "双键前跳投": ("both", "w", "jump"),
    "左右键跳投": ("both", "stand", "jump"),
    "走一步扔": ("lmb", "walk-step", "direct"), "跑一步扔": ("lmb", "walk-step", "direct"), "跑两步扔": ("lmb", "walk-step", "direct"),
    "跑一步跳投": ("lmb", "walk-step", "jump"), "跑两步跳投": ("lmb", "walk-step", "jump"), "跑三步跳投": ("lmb", "walk-step", "jump"),
    "跑跳投": ("lmb", "run", "jump"), "跑丢": ("lmb", "run", "direct"), "跑到最后跳投": ("lmb", "run", "jump"),
    "静步走两步跳投": ("lmb", "shift-w", "jump"),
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


NO5E = "5E 录的、聊天栏没印阵营，按用途记"

# ───── A 区 ─────
F = "A包点一线烟（跳投）"
S = F
N(F, "一线烟（右边烟）", "跳投", "大坡", origin="大坡", o="A包点", stand="右边烟站位", aim_file="右边烟瞄点",
  result="效果图", set=S,
  flags=["【起点】文件夹叫『A包点一线烟』，但站位截图的雷达印的官方地名是『A 点斜坡』——人站在 A 包点东边的长坡顶上，"
         "起点记到『大坡』——请确认",
         "【落点】两颗烟顺着坡道往坡下落（效果图里能看到坡下平台和橙色箱子），我按封坡道记到『大坡』——请看效果图改正",
         "【阵营】5E 录的没印阵营；在坡顶往坡下封『一线烟』我按 T 打完包点堵坡道记 T——也可能是 CT 堵 T 上坡，请确认"],
  note=join("一线烟=两颗烟一起封，效果图是两颗一起拍的", "练习服显示飞行 8.53 秒、反弹 5 次"))
N(F, "一线烟（左边烟）", "跳投", "大坡", origin="大坡", o="A包点", stand="左边烟站位", aim_file="左边烟瞄点",
  result="效果图", set=S, note="和右边烟同一张效果图；练习服显示飞行 5.45 秒、反弹 4 次")

F = "A坡沙袋一点多封"
S = F
N(F, "封包点瀑布烟", "站立扔", "A 包点", origin="沙袋", o="A坡沙袋", stand="狙击位满封烟站位",
  aim_file="包点瀑布烟瞄点（直接扔，注意用烟雾弹头对点）", result="A包、爆头位瀑布烟效果图", set=S, tags=["瀑布"],
  raw="直接扔（注意用烟雾弹头对点）",
  note=join("一点多封：同一个站位（沙袋堆旁）连封四颗烟，『狙击位满封烟站位』全文件夹共用",
            "聊天栏 [T] 道具天才，出手时印『A 点斜坡』"))
N(F, "封爆头位瀑布烟", "跳投", "A 包点", origin="沙袋", o="A坡沙袋", stand="狙击位满封烟站位",
  aim_file="爆头位瀑布烟瞄点（跳投）", result="A包、爆头位瀑布烟效果图", set=S, tags=["瀑布"],
  note="『爆头位』是包点边上能探头架枪的位置，落点记到『A 包点』；效果图和上面那颗共用一张")
N(F, "封A厅侧洞烟", "跑一步跳投", "A 包点", origin="沙袋", o="A坡沙袋", stand="狙击位满封烟站位",
  aim_file="A厅侧洞烟瞄点（跑一步跳投）", result="A厅侧洞烟效果图", set=S,
  flags=["【落点】『A厅侧洞』报点表里没有这个名字——效果图里烟堵的是一个洞口/夹层，我按包点边的洞口记到『A 包点』，"
         "请看效果图改正"])
N(F, "封狙击位满封烟", "跳投", "狙位", origin="沙袋", o="A坡沙袋", stand="狙击位满封烟站位",
  aim_file="狙击位满封烟瞄点（跳投）", result="狙击位满封烟效果图", set=S,
  note="『狙击位』=A 包点后面 CT 架狙的位置（官方地名『A 点后方』），报点表记『狙位』；烟把狙位的视野整个堵死（满封）")

F = "A小单向烟（站立扔）"
N(F, "单向烟", "站立扔", "A小", origin="A小", o="A小",
  flags=["【落点】单向烟挂在 A小上方的台沿上（瞄点是往头顶的台子上扔、烟挂在台沿），挡的具体是 A 连接还是 A 包点方向"
         "下来的视线我看不准——落点先记『A小』，请看效果图改正"],
  note=join("聊天栏没印信息（像完美平台录的、没印阵营），按用途记 T：T 拿狙守 A小，烟挡上面下来的视线、自己能单向看",
            "官方雷达把这片叫『侧部』，对应报点表『A小』"))

# ───── B 区 ─-----
F = "B下封一线烟"
S = F
FL04 = "【配对】这个文件夹里 png 一版、jpg 一版（两版几选一即可），我按扩展名配的瞄点和效果图——请扫一眼对不对"
N(F, "封一线烟（右边·瞄点①）", "站立扔", "下层B楼梯", origin="B楼梯", o="B下", aim_file="右边烟瞄点1（站立扔）",
  result="效果图1", set=S, flags=[FL04],
  note=join("效果图1 是第一版两颗烟一起拍的效果", "官方雷达把这片楼梯井叫『A 坑』，朋友叫『B下』，报点表记到『B楼梯』，"
            "烟落进井下层（『下层B楼梯』）", "聊天栏 [T]，按 T 下包后堵楼梯井记"))
N(F, "封一线烟（左边·瞄点①，跳投）", "跳投", "下层B楼梯", origin="B楼梯", o="B下", aim_file="左边烟瞄点1（跳投）",
  result="效果图1", set=S, note="和右边烟瞄点①共用效果图1")
N(F, "封一线烟（右边·瞄点②）", "站立扔", "下层B楼梯", origin="B楼梯", o="B下", aim_file="右边烟瞄点2（站立扔）",
  result="效果图2", set=S, note="第二版的效果图（jpg 那版）")
N(F, "封一线烟（左边·瞄点②，站立扔）", "站立扔", "下层B楼梯", origin="B楼梯", o="B下",
  aim_file="左边烟瞄点2（站立扔，注意用-3y对点）", result="效果图2", set=S, raw="站立扔，注意用-3y对点",
  note="朋友原话标注『注意用-3y对点』")

F = "B下满烧B包点火（跳投）"
N(F, "满烧B包点火", "跳投", "B 包点", origin="B楼梯", o="B下", tags=["满烧"],
  note=join("从 B 楼梯井里把火烧上包点，满烧一整片", "站位雷达印『A 坑』（B 包点边的楼梯井，朋友叫『B下』），起点记『B楼梯』",
            "聊天栏 [T] 拿燃烧瓶，和用途（T 烧包点再上）一致"))

# ───── 中路、匪家 ─────
F = "中路反清瞬爆闪"
N(F, "反清瞬爆闪", "站立扔", "中路", side="CT", origin="警家", o="警家", tags=["瞬爆"],
  flags=["【起点】文件夹叫『中路反清瞬爆闪』，但站位雷达印的是『CT起始点』——人站在警家往中路的通道口，"
         "闪是从警家方向反清中路用的，起点记『警家』——请确认"],
  note=join(NO5E + " CT（反清=T 往中路推时闪他）", "瞄点是往通道口的黄布包上扔、弹进中路通道",
            "练习服显示飞行 1.52 秒、反弹 3 次；投法文件夹没写，按直投记"))

F = "中路封A连烟（跳投）"
N(F, "封A连烟", "跳投", "A连接", origin="中路", o="中路",
  note="出手时聊天栏印『中路』（[T] 绝顶道具投掷手）；瞄点雷达印『A 连接』——站位在中路靠 A 连接的一带，烟封住 A 连接口")

F = "匪家封A小烟（跳投）"
N(F, "封A小烟", "跳投", "A小", origin="匪家", o="匪家",
  note="聊天栏 [T]，出手时印『T起始点』；从匪家把烟封到 A小口")

F = "匪家烧B楼梯（跳投）"
N(F, "烧B楼梯火", "跳投", "下层B楼梯", origin="长廊", o="匪家", stand="站位",
  flags=["【起点】文件夹叫『匪家烧B楼梯』，但站位截图的雷达印的官方地名是『隧道』（T 往下层去的通道，报点表这片是"
         "『长廊/连接』）——起点先记『长廊』，请朋友改正"],
  note=join("烧的是通往 B 包点的楼梯井（从下层往上烧，清楼梯上的 CT）", NO5E + " T",
            "练习服显示飞行 1.77 秒、反弹 1 次"))

F = "狙击位回防烟火"
S = F
N(F, "回防烧箱子火", "跳投", "红箱", side="CT", origin="狙位", o="狙击位", aim_file="火瞄点（跳投）", result="火效果图",
  set=S,
  flags=["【阵营】聊天栏练习方是 [T]、拿的还是燃烧瓶（T 的火），但从 A 点后方往包点这边扔烟火是 CT 回防的用法，"
         "按用途记 CT——请确认（本文件夹三颗都这样）",
         "【落点】火落在狙击位正前方的集装箱上，我记到『红箱』——是红箱还是包点边上的箱子，请看效果图改正"],
  note="官方雷达把这片叫『A 点后方』（A 包点靠警家那侧），朋友叫『狙击位』，报点表记『狙位』")
N(F, "回防封烟（站立扔）", "站立扔", "大坡", side="CT", origin="狙位", o="狙击位", aim_file="烟瞄点1（站立扔）",
  result="烟效果图1", set=S,
  note="烟往吊塔/坡道方向封，落点看效果图在坡顶一带，先记『大坡』")
N(F, "回防封烟（双键跳投）", "双键跳投", "大坡", side="CT", origin="狙位", o="狙击位", aim_file="烟瞄点2（双键跳投）",
  result="烟效果图2", set=S, note="同一颗烟的另一种扔法，两版几选一即可")

F = "电箱后补B楼梯烟（跳投）"
N(F, "补B楼梯烟", "跳投", "B楼梯", origin="电箱", o="电箱后", tags=["补烟"],
  note=join("站在 B 包点的电箱后面，把烟下到 B 楼梯井里", NO5E + " T（按『补烟』理解成下包后拦 CT 从楼梯回防；"
            "也可能是 CT 方向的用法，朋友核对时留意）", "站位雷达印『炸弹安放区 B』", "练习服显示飞行 4.95 秒、反弹 6 次"))

# ─----- CT 一侧 ─-----
F = "警家出生位封B下烟（跳投）"
N(F, "封B下烟", "跳投", "下层B楼梯", side="CT", origin="警家", o="警家出生位",
  note=join("『B下』=B 包点下面的楼梯井（官方雷达叫『A 坑』，朋友叫『B下』），烟从警家出生位下进井里，拦 T 上 B，"
            "落点记到『下层B楼梯』", NO5E + " CT"))

F = "警家快速烧中路通道火（跑两步扔）"
N(F, "快速烧中路通道火", "跑两步扔", "中厅", side="CT", origin="警家", o="警家",
  note=join("『中路通道』=警家往中路的通道口，落点记到『中厅』——拿不准请看效果图改正",
            "站位雷达印『B 点后方』（警家靠 B 那侧），起点记『警家』", NO5E + " CT（烧通道拖 T 走中路）",
            "手里拿的是红色燃烧弹，和 CT 一致", "练习服显示飞行 2.02 秒、反弹 1 次"))

F = "警家烧B包点火（前跳投）"
N(F, "烧B包点火", "前跳投", "B 包点", side="CT", origin="警家", o="警家",
  flags=["【阵营】聊天栏练习方是 [T]、拿的是燃烧瓶（T 的火），但从警家往 B 包点烧火是 CT 的用法（烧包点拖时间/烧包），"
         "按用途记 CT——请确认"],
  note="站在警家往 B 包点里烧，火盖住包点上橙色箱子那片")

F = "跳台炸中路通道雷（跳投）"
N(F, "炸中路通道雷", "跳投", "中厅", origin="中路", o="跳台", typ="he", raw="跳台炸中路通道雷",
  flags=["【起点】文件夹写『跳台』，但站位雷达印的官方地名是『中路』（中路的木跳台一带）；报点表的『跳台』在 B 包点边上，"
         "和这里对不上——起点先记『中路』，请改正"],
  note=join("『中路通道』=中路靠警家那头的室内通道（和警家快速烧中路通道火是同一片），落点记到『中厅』——拿不准请看效果图改正",
            NO5E + " T（雷清通道里的 CT）", "练习服显示飞行 1.62 秒、反弹 0 次，两颗雷同点位"))
