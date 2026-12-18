# -*- coding: utf-8 -*-
"""朋友收藏导入：朋友发回的核对结果（跑图收藏核对-<Map>.json）+ 核对页初始条目（build_review --dump 的产物）
→ data/entries/<id>.md + media/<map>/<id>/。默认只演练（不写任何文件），带 --apply 才真写。
用法：python -X utf8 import_review.py <朋友结果目录> <初始条目目录> [--skip=mirage,...] [--only=Mirage,...] [--apply] [--maxw=1440] [--q=85]
规矩：一律 draft；署名 = 结果里的 creator/creatorUrl；全部打上作者标签（和自己的条目分得开）；
include=false 的不导；图片从收藏原图转成 jpg（宽 ≤ maxw、单图 ≤1MB），槽位名照核对页。
朋友结果之外的字段修正放同目录 review_overrides.json（不入代码），导入时打印每一条。"""
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
_opts = {a[2:].split("=", 1)[0]: (a[2:].split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
BACK, INIT = Path(_args[0]), Path(_args[1])
APPLY = "apply" in _opts
MAXW, Q = int(_opts.get("maxw", 1440)), int(_opts.get("q", 85))
ONLY = {s.strip() for s in _opts["only"].split(",") if s.strip()} if _opts.get("only") else None   # --only=Mirage：只导这些图
SKIP = {s.strip().lower() for s in _opts.get("skip", "mirage").split(",") if s.strip()}
SRC = Path(r"D:\download\quark xiazai\CS2跑图(2)")   # 收藏原图（只读）
TAG_FIX = {"fake": "假烟"}                            # 朋友的同义词 → 现有标签用词
# 朋友的结果之外，入库前确认后的字段覆盖：review_overrides.json（{"<地图>": {"<id>": {"字段": 值, "why": "依据}}}）
OVR_PATH = HERE / "review_overrides.json"
OVR = json.loads(OVR_PATH.read_text(encoding="utf-8")) if OVR_PATH.is_file() else {}

spec = importlib.util.spec_from_file_location("pb", PROJ / "tools" / "pb.py")
pb = importlib.util.module_from_spec(spec)
sys.modules["pb"] = pb
spec.loader.exec_module(pb)
from PIL import Image  # noqa: E402  开发会话可选依赖

cal = json.loads((PROJ / "data" / "callouts.json").read_text(encoding="utf-8"))
maps = json.loads((PROJ / "data" / "maps.json").read_text(encoding="utf-8"))
by_name = {v["name"]: k for k, v in maps.items()}
init = {}
for p in INIT.glob("*.json"):
    d = json.loads(p.read_text(encoding="utf-8"))
    init[d["map"]] = {r["id"]: r for r in d["rows"]}

used = set()
for p in (PROJ / "data" / "entries").glob("*.md"):
    used.add(p.stem)


def next_id(mkey, side, typ):
    short = mkey[3:] if mkey.startswith("de_") else mkey
    side = side.lower()   # id 全小写（Windows 下 dust2-T-… 会撞上已有的 dust2-t-…）
    typ = "molotov" if typ == "molotov" else typ
    n = 1
    while f"{short}-{side}-{typ}-{n:02d}" in used:
        n += 1
    sid = f"{short}-{side}-{typ}-{n:02d}"
    used.add(sid)
    return sid


def canon(mkey, name):
    """别名换成报点表里的正式名（spots / 过滤只认正式名）。"""
    for c in cal.get(mkey, []):
        if name == c["name"] or name in (c.get("search") or []):
            return c["name"]
    return name


THROW = r"(原地|蹲下|W|走一步|静步|跑|双方)?(左键|右键|双键)(跳投|直投)"


def short_title(t):
    """核对页标题 = 阵营 + 名字 + 投法；卡片上阵营和投法本来就是徽章，这里只留名字。"""
    t = re.sub(r"^(T|CT|双方) ", "", t.strip())
    t = re.sub(r"[，,]\s*" + THROW + r"(（[^）]*）)?$", "", t).strip()
    return t or None


def encode(src):
    """原图 → jpg 字节（宽 ≤ MAXW、≤1MB：先降质量后缩宽）。返回 (字节, 宽, 高)。"""
    im = Image.open(src)
    im = im.convert("RGB")
    if im.width > MAXW:
        im = im.resize((MAXW, round(im.height * MAXW / im.width)), Image.LANCZOS)
    w, q = im.width, Q
    while True:
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
        if buf.tell() <= 1048576 or q > 72:
            if buf.tell() <= 1048576:
                break
            q -= 6
            continue
        w = round(w * 0.85)
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        q = Q
    return buf.getvalue(), im.width, im.height


plan, problems = [], []
for p in sorted(BACK.glob("*.json")):
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    m = d.get("map")
    if m.lower() in SKIP or (ONLY and m not in ONLY):
        continue
    mkey, rows = by_name.get(m), init.get(m)
    if not mkey or not rows:
        problems.append(f"不认识的地图或没有初始条目：{m}")
        continue
    if (d.get("creator"), d.get("creatorUrl")) != ("Ste7en卡卡", "https://space.bilibili.com/2802167"):
        problems.append(f"{m}：署名不对 {d.get('creator')!r} {d.get('creatorUrl')!r}")
    creator_tag = d["creator"]
    applied = set()
    for e in d.get("entries") or []:
        for fld, val in (OVR.get(m, {}).get(e.get("id")) or {}).items():
            if fld == "why":
                continue
            print(f"  覆盖 {m} {e['id']} {fld}: {json.dumps(e.get(fld), ensure_ascii=False)} → {json.dumps(val, ensure_ascii=False)}"
                  f"（{OVR[m][e['id']].get('why', '')}）")
            e[fld] = val
            applied.add(e["id"])
        if not e.get("include", True):
            continue
        r = rows.get(e["id"])
        if r is None:
            problems.append(f"{m} {e['id']}：初始条目里没有")
            continue
        if e.get("confirmed") is False and r["flags"]:
            problems.append(f"{m} {e['id']}：带疑问但没勾确认")
        side, typ = e["side"], e["type"]
        if side not in ("T", "CT", "both") or typ not in ("smoke", "flash", "molotov", "he"):
            problems.append(f"{m} {e['id']}：枚举不合法 {side} {typ}")
            continue
        sid = next_id(mkey, side, typ)
        origin = canon(mkey, e["origin"])
        target = [canon(mkey, t) for t in e["target"]]
        tags = [TAG_FIX.get(t, t) for t in (e.get("tags") or [])]
        if creator_tag not in tags:
            tags.append(creator_tag)
        title = short_title(e["title"]) or r["name"]
        body = (e.get("note") or "").strip()
        fm = {"id": sid, "map": mkey, "side": side, "type": typ, "click": e["click"], "move": e["move"],
              "action": e["action"], "origin": origin, "target": target, "title": title, "oneline": e["oneline"].strip(),
              "difficulty": "normal", "phase": ["default"], "status": "draft",
              "spots": [origin] + [t for t in target if t != origin], "tags": tags, "related": [],
              "sets": [e["set"]] if e.get("set") else [],
              "source": {"kind": "video", "creator": d["creator"], "url": d["creatorUrl"]}}
        fm = {k: fm[k] for k in [f["key"] for f in pb.FIELD_REGISTRY["entry"]] if k in fm}
        imgs = [(i["slot"], i["rel"]) for i in r["images"]]
        if not any(s == "2-aim" for s, _ in imgs):
            problems.append(f"{m} {e['id']}：没有瞄点图")
        plan.append({"map": m, "sid": sid, "fm": fm, "body": body, "imgs": imgs, "old": e["id"]})
    # 覆盖文件里写了、但朋友结果里没有（或不导）的条目 → 提醒，免得覆盖悄悄失效
    for oid in sorted(set(OVR.get(m, {})) - applied):
        problems.append(f"{m} {oid}：覆盖文件里有它，但朋友结果里没有这条（或没勾导入）")

# ---- 演练统计：把每张要导的图都压一遍，量总体积（真写的时候用同一份字节，不压第二遍）----
blobs, uniq_bytes = {}, 0
for it in plan:
    for slot, rel in it["imgs"]:
        if rel not in blobs:
            b, w, h = encode(SRC / rel)
            blobs[rel] = b
            uniq_bytes += len(b)
per_map, n_img = {}, 0
for it in plan:
    per_map.setdefault(it["map"], [0, 0, 0])
    per_map[it["map"]][0] += 1
    per_map[it["map"]][1] += len(it["imgs"])
    per_map[it["map"]][2] += sum(1 for s, _ in it["imgs"] if s == "1-stand")
    n_img += len(it["imgs"])
for m, (n, i, s) in per_map.items():
    print(f"  {m:9s} 条目 {n:4d}｜图 {i:5d}（带站位图 {s}）")
total = sum(len(blobs[r]) for it in plan for _, r in it["imgs"])
print(f"合计：条目 {len(plan)}，图 {n_img} 张（不重复 {len(blobs)} 张），宽 ≤{MAXW} 质量 {Q}：仓库新增约 {total / 1048576:.0f} MB（单图均 {total / max(n_img, 1) / 1024:.0f} KB）")
for x in problems:
    print("  问题：", x)
if problems:
    sys.exit(1)
if not APPLY:
    print("演练结束（没写任何文件）。确认无误后加 --apply 真写。")
    sys.exit(0)

# ---- 真写 ----
for it in plan:
    text = pb.dump_doc(it["fm"], it["body"])
    dest = PROJ / "data" / "entries" / f"{it['sid']}.md"
    assert not dest.exists(), dest
    dest.write_text(text, encoding="utf-8", newline="\n")
    md = PROJ / "media" / it["fm"]["map"] / it["sid"]
    md.mkdir(parents=True, exist_ok=True)
    for slot, rel in it["imgs"]:
        (md / f"{slot}.jpg").write_bytes(blobs[rel])
print(f"已写入 {len(plan)} 条 -> data/entries/，图片 -> media/。接着跑 pb lint / pb build / pb test。")
