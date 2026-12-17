# -*- coding: utf-8 -*-
"""朋友收藏导入：把一张地图的报点表画到雷达图上（红点 + 名字），用来核对新报点的坐标落得对不对。
用法：python -I -X utf8 radar_preview.py <雷达图> <报点表片段 json（列表）> <输出 jpg>"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 1500
im = Image.open(sys.argv[1]).convert("RGBA")
bg = Image.new("RGBA", im.size, (16, 16, 20, 255))
bg.alpha_composite(im)
bg = bg.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
font = None
for cand in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\simsun.ttc"):
    if Path(cand).is_file():
        try:
            font = ImageFont.truetype(cand, 21)
            break
        except Exception:
            pass
font = font or ImageFont.load_default()
d = ImageDraw.Draw(bg)
pts = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
for i, c in enumerate(pts, 1):
    x, y = float(c["u"]) * SIZE, float(c["v"]) * SIZE
    d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(255, 60, 60), outline=(255, 255, 255), width=2)
    label = f"{i}.{c['name']}"
    d.text((x + 9, y - 12), label, fill=(255, 255, 255), font=font, stroke_width=3, stroke_fill=(0, 0, 0))
bg.save(sys.argv[3], "JPEG", quality=88)
print(f"画了 {len(pts)} 个报点 -> {sys.argv[3]}")
