# -*- coding: utf-8 -*-
"""朋友收藏导入：列出一张地图的全部文件夹、图片文件名，以及报点表和本项目现有条目，
供逐个判定阵营/起点/落点时对照。只读源目录。
用法：python -I -X utf8 list_map.py <收藏根目录> <地图文件夹名> <报点表键> <输出文件>"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / sys.argv[2]
KEY = sys.argv[3]
OUT = Path(sys.argv[4])
PROJ = Path(__file__).resolve().parent.parent.parent
IMG = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

cal = json.loads((PROJ / "data" / "callouts.json").read_text(encoding="utf-8"))
callouts = cal.get(KEY, [])
entries = sorted(p for p in (PROJ / "data" / "entries").glob("*.md") if p.name.startswith(KEY[3:] + "-"))

lines = []
lines.append(f"== 报点表 {KEY}（{len(callouts)} 个）")
for c in callouts:
    lines.append(f"{c['name']}  {c.get('u')},{c.get('v')}  搜索别名：{'、'.join(c.get('search') or []) or '无'}")
lines.append("")
lines.append(f"== 现有条目 {KEY[3:]}-*（{len(entries)} 条）")
for p in entries:
    text = p.read_text(encoding="utf-8")
    head = text.split("---", 2)[1] if text.startswith("---") else ""
    get = lambda k: (re.search(rf"^{k}:\s*(.+)$", head, re.M) or [None, ""])[1].strip() if re.search(rf"^{k}:", head, re.M) else ""
    lines.append(f"{get('id')} | {get('side')} | {get('type')} | {get('origin')} → {get('target')} | {get('title')} | status={get('status')} | source={get('source')}")
lines.append("")
sys.path.insert(0, str(Path(__file__).resolve().parent))   # 自己目录下的公共模块（目录可信）
from fi_common import IMG, unit_files, units  # noqa: E402

U = units(ROOT)          # 一个点位文件夹 = 直接含图片的目录；只装子文件夹的目录本身不算点位
lines.append(f"== 文件夹（{len(U)} 个点位文件夹）")
for i, (f, rel) in enumerate(U, 1):
    files = unit_files(f)          # 键 = 不含扩展名的文件名；同名不同扩展名时带扩展名（清单里要照这个写）
    n_stem = {}
    for key, p in files.items():
        n_stem[p.stem] = n_stem.get(p.stem, 0) + 1
    lines.append(f"[{i:02d}] {rel}  （{len(files)} 图）")
    for key, p in files.items():
        tip = "  ← 同名但扩展名不同：清单里要连扩展名一起写" if n_stem[p.stem] > 1 else ""
        lines.append(f"      {key}{tip}")
    others = [p.name for p in sorted(f.iterdir()) if p.is_file() and p.suffix.lower() not in IMG]
    if others:
        lines.append(f"      非图片：{'、'.join(others)}")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"报点 {len(callouts)} 个、现有条目 {len(entries)} 条、点位文件夹 {len(U)} 个 -> {OUT}")
