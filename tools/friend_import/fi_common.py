# -*- coding: utf-8 -*-
"""朋友收藏导入的公共小函数（prep_images / chat_sheets / list_map / folder_sheet / build_review 共用）。
一个「点位文件夹」= 直接含有图片文件的目录；收藏里偶尔有一层子文件夹（如 Cache 的『创意工坊』、Train 的出生位），
每个子文件夹各算一个点位。按路径排序，平铺地图的序号和最早的做法完全一致。"""
from pathlib import Path

IMG = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def units(root):
    """[(目录, 相对名)]，相对名用 / 连接（如『创意工坊/匪中封A小烟（跳投）』）。"""
    root = Path(root)
    out = []
    for d in sorted(p for p in root.rglob("*") if p.is_dir()):
        if any(p.is_file() and p.suffix.lower() in IMG for p in d.iterdir()):
            out.append((d, "/".join(d.relative_to(root).parts)))
    return out


def unit_files(d):
    """点位文件夹里直接含有的图片：{键: 路径}。键一般是不含扩展名的文件名；同一文件夹里有同名不同扩展名的文件
    （如 瞄点2.jpg 和 瞄点2.png）时，这几个改用带扩展名的完整文件名当键，免得互相覆盖。缩略图/HUD 摘图的文件名 = 键 + .jpg。"""
    ps = sorted(p for p in Path(d).iterdir() if p.is_file() and p.suffix.lower() in IMG)
    n = {}
    for p in ps:
        n[p.stem] = n.get(p.stem, 0) + 1
    return {(p.name if n[p.stem] > 1 else p.stem): p for p in ps}
