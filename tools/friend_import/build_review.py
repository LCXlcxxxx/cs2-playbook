# -*- coding: utf-8 -*-
"""朋友收藏导入：清单 → 核对页。校验清单里引用的图片都存在、每张图都被用到，然后生成
单文件核对页（缩略图走相对路径，原图走 file:// 链接）。
用法：python -X utf8 build_review.py <收藏根目录> <清单 manifest_xxx.py> <输出目录> <页面文件名> [--portable=<打包目录>]
带 --portable 是「发给朋友的便携包」模式：页面写进打包目录，缩略图从 build/_friend_import/<地图>/thumbs 拷到
打包目录的 thumbs/<地图>/ 下，不带本机原图路径（朋友可以在页面里选自己的收藏文件夹来看原图）。"""
import importlib.util
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

_args = [a for a in sys.argv[1:] if not a.startswith("--")]
_opts = {a[2:].split("=", 1)[0]: (a[2:].split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
SRC = Path(_args[0])
MANIFEST = Path(_args[1])
OUT_DIR = Path(_args[2])
PAGE = OUT_DIR / _args[3]
STAGE = Path(_opts["portable"]) if "portable" in _opts else None   # 便携包模式：打包目录
PROJ = Path(__file__).resolve().parent.parent.parent
IMG = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

spec = importlib.util.spec_from_file_location("manifest", MANIFEST)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
MAP = M.MAP

# 战术包去重：同一个包里同一颗道具的几种瞄点 / 站位 / 扔法是「二选一」，只留第一条在包里（HOWTO 三）；
# 默认不导的版本不占名额（朋友重新勾上也不会和包里那条重复）
import re  # noqa: E402


def _base(s):
    return re.sub(r"[（(].*?[)）]|[①②③④⑤⑥⑦⑧⑨⑩\s·]", "", s)


_kept, _demoted = {}, 0
for _inc in (True, False):
    for it in M.ITEMS:
        if not it["set"] or bool(it["include"]) is not _inc:
            continue
        k = (it["set"], _base(it["name"]))
        if k in _kept:
            it["note"] = "；".join(p for p in (it["note"], f"和『{_kept[k]}』是同一颗道具的不同版本（二选一），不进战术包") if p)
            it["set"] = None
            _demoted += 1
        else:
            _kept[k] = it["name"]

cal = json.loads((PROJ / "data" / "callouts.json").read_text(encoding="utf-8"))
callouts = cal.get(M.MAP_KEY, [])
MAP_CN = (json.loads((PROJ / "data" / "maps.json").read_text(encoding="utf-8")).get(M.MAP_KEY) or {}).get("cn") or MAP   # 中文名跟 maps.json 走
CAL_NAMES = [c["name"] for c in callouts]
CAL_ALL = set(CAL_NAMES) | {str(s) for c in callouts for s in (c.get("search") or [])}

MOVE_CN = {"stand": "原地", "crouch": "蹲下", "w": "W", "walk-step": "走一步", "shift-w": "静步", "run": "跑"}
CLICK_CN = {"lmb": "左键", "rmb": "右键", "both": "双键"}
SIDE_CN = {"T": "T", "CT": "CT", "both": "双方"}
TYPE_CN = {"smoke": "烟雾弹", "flash": "闪光弹", "molotov": "燃烧瓶", "he": "高爆手雷"}


def throw_cn(click, move, action):
    return MOVE_CN[move] + CLICK_CN[click] + ("跳投" if action == "jump" else "直投")


sys.path.insert(0, str(Path(__file__).resolve().parent))   # 自己目录下的公共模块（目录可信）
from fi_common import unit_files, units  # noqa: E402

# 一个点位文件夹 = 直接含图片的目录（子文件夹各算一个点位）；清单里写 SKIP = [...] 的文件夹整个不整理（如 Cache 的『创意工坊』）
U = units(SRC / MAP)
index = {rel: i for i, (_, rel) in enumerate(U, 1)}
files = {rel: unit_files(d) for d, rel in U}
leaf = {}
for _, rel in U:
    leaf.setdefault(rel.split("/")[-1], []).append(rel)
SKIP = set(getattr(M, "SKIP", []))
live = [rel for rel in index if not SKIP.intersection(rel.split("/"))]
used = {rel: set() for rel in live}
errors = []
rows = []
per_folder = {}


def resolve(f):
    """清单里的 folder 写相对名，或写叶子名（叶子名唯一时）都行。"""
    if f in used:
        return f
    same = [rel for rel in leaf.get(f, []) if rel in used]
    return same[0] if len(same) == 1 else None


for it in M.ITEMS:
    f = resolve(it["folder"])
    if f is None:
        errors.append(f"清单引用了不存在的文件夹（或被 SKIP 掉；重名时要写『父文件夹/子文件夹』）：{it['folder']}")
        continue
    k = per_folder.get(f, 0)
    per_folder[f] = k + 1
    rid = f"{index[f]:02d}{chr(97 + k)}"
    imgs = []

    def add(slot, stem, label):
        if not stem:
            return
        p = files[f].get(stem)
        if p is None:
            errors.append(f"[{rid}] 找不到图片：{f} / {stem}")
            return
        used[f].add(stem)
        rel = Path("thumbs") / f"{index[f]:02d}" / (stem + ".jpg")
        if STAGE is not None:   # 便携包：缩略图拷进打包目录（先跑过 prep_images 才有）
            src_t = PROJ / "build" / "_friend_import" / MAP / rel
            if not src_t.is_file():
                errors.append(f"[{rid}] 找不到缩略图（先跑 prep_images）：{src_t}")
            else:
                dst_t = STAGE / "thumbs" / MAP / rel.parent.name / rel.name
                dst_t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src_t, dst_t)
            rel = Path("thumbs") / MAP / rel.parent.name / rel.name
        imgs.append({"slot": slot, "label": label,
                     "thumb": "/".join(quote(s, safe="") for s in rel.parts),
                     "orig": "" if STAGE is not None else p.as_uri(),      # 便携包不带本机路径；rel = 收藏里的相对路径
                     "rel": f"{MAP}/{f}/{p.name}"})

    add("1-stand", it["stand"], "站位")
    add("2-aim", it["aim_file"] if it["aim_file"] is not None else it["aim"], "瞄点")
    add("4-result", it["result"], "效果")
    for i, x in enumerate(it["extra"], 1):
        add(f"5-alt{i}", x, x)
    # 标题 = 阵营 + o + 名字 + 投法；名字本身已经以起点开头时（『跳台』+『跳台烧警亭死点火』）不再重复起点
    head = it["name"] if len(it["o"]) >= 2 and it["name"].startswith(it["o"]) else it["o"] + it["name"]
    title = it["title"] or f"{SIDE_CN[it['side']]} {head}，{throw_cn(it['click'], it['move'], it['action'])}"
    rows.append({
        "id": rid, "n": index[f], "folder": f, "name": it["name"], "raw": it["raw"], "throwRaw": it["throwRaw"],
        "side": it["side"], "origin": it["origin"], "o": it["o"], "target": it["target"], "type": it["type"],
        "click": it["click"], "move": it["move"], "action": it["action"],
        "title": title, "oneline": it["oneline"] or (throw_cn(it["click"], it["move"], it["action"])
                                                     + (f"（{it['cue']}）" if it["cue"] else "")),
        "tags": it["tags"], "set": it["set"], "note": it["note"], "flags": it["flags"],
        "include": it["include"], "confirmed": False, "images": imgs,
        "folderUri": "" if STAGE is not None else (SRC / MAP / f).as_uri(),
    })

for f in live:
    unused = sorted(set(files[f]) - used[f])
    if unused and f in per_folder:
        errors.append(f"[{index[f]:02d}] 这些图没被任何一条用到：{f} / {unused}")
    if f not in per_folder and files[f]:
        errors.append(f"[{index[f]:02d}] 整个文件夹没进清单：{f}")

for r in rows:
    for field in ("origin",):
        if r[field] not in CAL_ALL:
            errors.append(f"[{r['id']}] 起点不在报点表：{r[field]}")
    for t in r["target"]:
        if t not in CAL_ALL:
            errors.append(f"[{r['id']}] 落点不在报点表：{t}")

data = {
    "map": MAP, "mapCn": MAP_CN,
    # 署名：清单里的 CREATOR / CREATOR_URL / SOURCE_KIND（没写就按「朋友」）
    "creator": getattr(M, "CREATOR", "朋友"), "creatorUrl": getattr(M, "CREATOR_URL", ""),
    "sourceKind": getattr(M, "SOURCE_KIND", "friend"), "rows": rows,
    "callouts": CAL_NAMES, "calAll": sorted(CAL_ALL),
    "cn": {"move": MOVE_CN, "click": CLICK_CN, "side": SIDE_CN, "type": TYPE_CN, "action": {"direct": "直投", "jump": "跳投"}},
    "folders": [{"n": index[f], "name": f, "count": per_folder.get(f, 0)} for f in live],
    "portable": STAGE is not None,
    "radar": f"radar/{MAP}.jpg" if STAGE is not None and (STAGE / "radar" / f"{MAP}.jpg").is_file() else "",
    "builtAt": datetime.now().isoformat(timespec="seconds"),
}
OUT_DIR.mkdir(parents=True, exist_ok=True)
tpl = (Path(__file__).resolve().parent / "review_template.html").read_text(encoding="utf-8")
payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
html = tpl.replace("__DATA__", payload)
PAGE.write_text(html, encoding="utf-8", newline="\n")

n_flag = sum(1 for r in rows if r["flags"])
if "dump" in _opts:   # --dump=<文件>：把核对页的初始条目另存一份 JSON（朋友发回的结果要和它逐条对比）
    Path(_opts["dump"]).write_text(json.dumps({"map": MAP, "builtAt": data["builtAt"], "rows": rows}, ensure_ascii=False, indent=1),
                                   encoding="utf-8", newline="\n")
n_inc = sum(1 for r in rows if r["include"])
print(f"{MAP}：{len(rows)} 颗，其中带疑问 {n_flag} 颗，默认导入 {n_inc} 颗，默认不导 {len(rows) - n_inc} 颗")
print(f"战术包 {len({r['set'] for r in rows if r['set']})} 个；带站位图 {sum(1 for r in rows if any(i['slot'] == '1-stand' for i in r['images']))} 颗，"
      f"缺效果图 {sum(1 for r in rows if not any(i['slot'] == '4-result' for i in r['images']))} 颗"
      + (f"；同一道具的其它版本移出战术包 {_demoted} 颗" if _demoted else ""))
print(f"页面大小 {PAGE.stat().st_size / 1024:.0f} KB -> {PAGE}")
if errors:
    print("校验问题：")
    for e in errors:
        print("   ", e)
    sys.exit(1)
print("校验通过：清单引用的图都在、每张图都被用到、起点落点都在报点表里")
