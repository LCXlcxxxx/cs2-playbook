# -*- coding: utf-8 -*-
"""朋友收藏导入：打印一个文本文件里含某关键字的行（行号 + 截断的内容）——查代码/模板里的措辞用。
用法：python -X utf8 _scan.py <文件> <关键字>"""
import sys
from pathlib import Path

path, needle = Path(sys.argv[1]), sys.argv[2]
for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
    if needle in line:
        print(i, line.strip()[:240])
