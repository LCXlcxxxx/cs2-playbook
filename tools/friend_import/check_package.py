# -*- coding: utf-8 -*-
"""给核对包目录（打包目录，或解压出来的那份）里的每张核对页跑一遍 _check_review.py，只打印摘要；跑完删掉 _check 产物目录。
用法：python -X utf8 check_package.py <目录>（需要 Playwright）"""
import shutil
import subprocess
import sys
from pathlib import Path

STAGE = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
bad = 0
for page in sorted(STAGE.glob("核对页-*.html")):
    out = STAGE / "_check"
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "_check_review.py"), str(page), str(out)],
                       capture_output=True, text=True, encoding="utf-8")
    lines = r.stdout.strip().splitlines()
    keep = [l for l in lines if l.startswith(("统计", "便携包", "加载失败", "页面上的缩略图", "『全部』", "console/"))]
    print(f"== {page.name}  退出码 {r.returncode}")
    for l in keep:
        print("   ", l)
    if r.returncode != 0:
        bad += 1
        print("   ……完整输出：")
        for l in lines[-15:]:
            print("   ", l)
        if r.stderr.strip():
            print("   stderr：", r.stderr.strip()[-600:])
shutil.rmtree(STAGE / "_check", ignore_errors=True)
print("没过的页面数：", bad)
sys.exit(1 if bad else 0)
