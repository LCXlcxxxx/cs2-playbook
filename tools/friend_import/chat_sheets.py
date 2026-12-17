# -*- coding: utf-8 -*-
"""朋友收藏导入：把一张地图里所有「效果图/落点」图的左下聊天栏裁成条，拼成大字条。
每行一张图：[文件夹序号 文件名] + 聊天栏原尺寸裁条（练习服会在扔出时打印「[T]/[CT] xxx @地名: 道具名!」）。
只读源目录。用法：python -I -X utf8 chat_sheets.py <收藏根目录> <地图文件夹名> <输出目录>"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))   # 自己目录下的公共模块（目录可信）
from fi_common import units  # noqa: E402

ROOT = Path(sys.argv[1]) / sys.argv[2]
OUT = Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
ROWS = 10
CHAT = (0, 880, 760, 1000)
LABEL_W = 230
GAP = 6

font = None
for cand in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\simsun.ttc"):
    if Path(cand).is_file():
        try:
            font = ImageFont.truetype(cand, 15)
            break
        except Exception:
            pass
if font is None:
    font = ImageFont.load_default()

rows = []
for i, (folder, rel) in enumerate(units(ROOT), 1):
    for src in sorted(p for p in folder.iterdir() if p.is_file()):
        if not re.search(r"效果|落点", src.name):
            continue
        try:
            im = Image.open(src).convert("RGB")
        except Exception:
            continue
        kx, ky = im.width / 1440, im.height / 1080
        box = (round(CHAT[0] * kx), round(CHAT[1] * ky), round(CHAT[2] * kx), round(CHAT[3] * ky))
        rows.append((f"[{i:02d}] {rel.split('/')[-1][:9]} / {src.stem[:8]}", im.crop(box)))

per = ROWS
n = 0
for s in range(0, len(rows), per):
    chunk = rows[s:s + per]
    W = LABEL_W + 760 + GAP * 2
    H = sum(r[1].height + GAP for r in chunk) + GAP
    sheet = Image.new("RGB", (W, H), (20, 20, 24))
    d = ImageDraw.Draw(sheet)
    y = GAP
    for label, crop in chunk:
        strip = crop.resize((760, round(crop.height * 760 / crop.width)), Image.LANCZOS)
        sheet.paste(strip, (LABEL_W, y))
        d.text((8, y + 4), label, fill=(255, 220, 120), font=font)
        y += strip.height + GAP
    n += 1
    sheet.save(OUT / f"chat_{n:02d}.jpg", "JPEG", quality=85, optimize=True)
print(f"{len(rows)} 张效果图 -> {n} 张大字条 -> {OUT}")
