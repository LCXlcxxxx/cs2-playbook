# -*- coding: utf-8 -*-
"""朋友收藏导入：给一张地图的全部图片生成
  1) 缩略图 thumbs/（核对页用，宽 420）
  2) HUD 摘图 hud/（雷达+地名 / 聊天栏 / 道具名 四块裁在一张小图上，供 AI 快速读阵营、站位地名、道具）
只读源目录。用法：python -I -X utf8 prep_images.py <收藏根目录> <地图文件夹名> <输出目录>"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))   # 自己目录下的公共模块（目录可信）
from fi_common import unit_files, units  # noqa: E402

ROOT = Path(sys.argv[1]) / sys.argv[2]
OUT = Path(sys.argv[3])
THUMB_W = 420
# 源图 1440×1080。四个信息区：整图缩小 / 雷达+地名 / 右下道具名 / 左下聊天栏
FULL_W = 720
RADAR = (0, 0, 300, 340)
NADE = (1080, 1022, 1440, 1080)
CHAT = (0, 930, 760, 1000)
GAP = 10


def fit(im, box_w, box_h):
    k = min(box_w / im.width, box_h / im.height)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def hud(src, dst):
    im = Image.open(src).convert("RGB")
    if im.size != (1440, 1080):   # 尺寸不同的按比例换算四个区域
        kx, ky = im.width / 1440, im.height / 1080
        sc = lambda b: tuple(round(v * (kx if i % 2 == 0 else ky)) for i, v in enumerate(b))
        radar, nade, chat = sc(RADAR), sc(NADE), sc(CHAT)
    else:
        radar, nade, chat = RADAR, NADE, CHAT
    full = fit(im, FULL_W, FULL_W * 1080 // 1440)
    r = fit(im.crop(radar), 300, 340)
    n = fit(im.crop(nade), 300, 70)
    c = fit(im.crop(chat), FULL_W, 110)
    W = FULL_W + GAP + 300
    H = max(full.height, r.height + GAP + n.height) + GAP + c.height
    canvas = Image.new("RGB", (W, H), (24, 24, 28))
    canvas.paste(full, (0, 0))
    canvas.paste(r, (FULL_W + GAP, 0))
    canvas.paste(n, (FULL_W + GAP, r.height + GAP))
    canvas.paste(c, (0, max(full.height, r.height + GAP + n.height) + GAP))
    canvas.save(dst, "JPEG", quality=82, optimize=True)


n_t = n_h = 0
for idx, (folder, rel) in enumerate(units(ROOT), 1):     # 一个点位文件夹 = 直接含图片的目录（子文件夹各算一个点位）
    for key, src in unit_files(folder).items():            # 键 = 不含扩展名的文件名；同名不同扩展名时带扩展名（见 fi_common）
        thumb_dir = OUT / "thumbs" / f"{idx:02d}"          # 缩略图按文件夹序号放（路径里不带特殊字符）
        hud_dir = OUT / "hud" / rel.replace("/", "／")       # HUD 摘图按文件夹名放（AI 看图用；子文件夹用全角斜杠连父文件夹）
        for old_dir in (thumb_dir, hud_dir):                # 重跑时先清掉上次的产物，免得改过名的旧图留下来
            if old_dir.is_dir():
                for old in old_dir.glob("*.jpg"):
                    old.unlink()
        try:
            im = Image.open(src)
            im.draft("RGB", (THUMB_W * 2, THUMB_W * 2))
            rgb = im.convert("RGB")
        except Exception:
            continue   # 不是图片（如 Config 文件）
        thumb_dir.mkdir(parents=True, exist_ok=True)
        hud_dir.mkdir(parents=True, exist_ok=True)
        k = THUMB_W / rgb.width
        rgb.resize((THUMB_W, max(1, round(rgb.height * k))), Image.LANCZOS).save(
            thumb_dir / (key + ".jpg"), "JPEG", quality=78, optimize=True)
        n_t += 1
        hud(src, hud_dir / (key + ".jpg"))
        n_h += 1
print(f"缩略图 {n_t} 张，HUD 摘图 {n_h} 张 -> {OUT}")
