# -*- coding: utf-8 -*-
"""build_exe.py — 打包「CS2 道具速查」桌面版单文件 exe（I58）。

用法（开发会话）：
    python tools\\build_exe.py

产物：
    dist\\CS2道具速查.exe         单文件、双击即用、托盘常驻
    （若已装 PyInstaller；否则打印安装提示）

设计：
    · --noconsole：不弹黑框
    · --onefile：单文件，拷走就能用（数据仍读写 exe 所在目录）
    · 复用 tools/pb_app.py（HTTP 服务 + token + 白名单）与 tools/pb_tray.py（托盘）
    · 图标即时生成（PIL），不依赖外部 ico 素材
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build" / "_exe"
NAME = "CS2道具速查"


def make_icon(path: Path) -> bool:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8, 8, size - 9, size - 9], radius=56,
                        fill=(16, 20, 28, 255), outline=(90, 162, 247, 255), width=10)
    font = None
    for f in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf"):
        try:
            font = ImageFont.truetype(f, 104)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()
    d.text((size / 2, size / 2 - 2), "GO", font=font,
           fill=(110, 231, 168, 255), anchor="mm")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, sizes=[(256, 256), (64, 64), (48, 48), (32, 32), (16, 16)])
    return True


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("缺少 PyInstaller。安装后再试：")
        print("    python -m pip install pyinstaller")
        return 1

    DIST.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)

    icon = BUILD / "go.ico"
    has_icon = make_icon(icon)
    print(f"图标：{'已生成 ' + str(icon) if has_icon else '跳过（Pillow 缺失）'}")

    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onefile", "--noconsole",
        "--name", NAME,
        "--distpath", str(DIST),
        "--workpath", str(BUILD / "work"),
        "--specpath", str(BUILD),
        "--paths", str(ROOT / "tools"),
        "--hidden-import", "pystray._win32",
        "--hidden-import", "PIL._tkinter_finder",
        "--collect-submodules", "pystray",
        str(ROOT / "tools" / "pb_tray.py"),
    ]
    if has_icon:
        args[-1:-1] = ["--icon", str(icon)]

    print("开始打包（首次约 1-2 分钟）…")
    r = subprocess.run(args, cwd=str(ROOT))
    if r.returncode != 0:
        print("打包失败。")
        return r.returncode

    exe = DIST / f"{NAME}.exe"
    if not exe.exists():
        print("打包完成但未找到 exe。")
        return 1
    print(f"\n完成：{exe}（{exe.stat().st_size / 1048576:.1f} MB）")
    print("双击它即可：托盘出现 GO 图标 + 自动弹出应用窗口。")
    print("把它放在项目根目录（与 index.html 同级）使用。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
