# -*- coding: utf-8 -*-
"""朋友收藏导入：把一个文件夹的全部缩略图拼成一张带文件名标签的大图（AI 判断站位/瞄点/效果怎么配对时看）。
用法：python -X utf8 folder_sheet.py <缩略图根目录（含 thumbs/NN）> <收藏根目录> <地图文件夹名> <输出目录> <文件夹序号>..."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

THUMBS = Path(sys.argv[1])
ROOT = Path(sys.argv[2]) / sys.argv[3]
OUT = Path(sys.argv[4])
COLS = 4
GAP = 8
LABEL_H = 46
FONT = None
for cand in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\simsun.ttc"):
    if Path(cand).is_file():
        try:
            FONT = ImageFont.truetype(cand, 16)
            break
        except Exception:
            pass
if FONT is None:
    FONT = ImageFont.load_default()

sys.path.insert(0, str(Path(__file__).resolve().parent))   # 自己目录下的公共模块（目录可信）
from fi_common import units  # noqa: E402

U = units(ROOT)          # 一个点位文件夹 = 直接含图片的目录（子文件夹各算一个点位）
OUT.mkdir(parents=True, exist_ok=True)
for arg in sys.argv[5:]:
    nn = f"{int(arg):02d}"
    folder, rel = U[int(nn) - 1]
    thumbs = [(p, Image.open(p)) for p in sorted((THUMBS / nn).glob("*.jpg"))]
    rows = (len(thumbs) + COLS - 1) // COLS
    w = max(im.width for _, im in thumbs) if thumbs else 420
    h = max(im.height for _, im in thumbs) if thumbs else 315
    sheet = Image.new("RGB", (COLS * (w + GAP) + GAP, rows * (h + LABEL_H + GAP) + GAP + 30), (20, 20, 24))
    d = ImageDraw.Draw(sheet)
    d.text((GAP, 6), f"[{nn}] {rel}", fill=(255, 220, 120), font=FONT)
    for i, (t, im) in enumerate(thumbs):
        x = GAP + (i % COLS) * (w + GAP)
        y = 30 + (i // COLS) * (h + LABEL_H + GAP)
        d.text((x, y), t.stem, fill=(140, 220, 255), font=FONT)
        sheet.paste(im, (x, y + LABEL_H - 4))
    dst = OUT / f"sheet_{nn}.jpg"
    sheet.save(dst, "JPEG", quality=80, optimize=True)
    print(f"[{nn}] {rel}：{len(thumbs)} 张 -> {dst.name}（{sheet.width}x{sheet.height}）")
