# -*- coding: utf-8 -*-
"""朋友收藏核对包：把各地图的核对页 + 缩略图 + 报点位置图 + 入口页 + 使用说明 打成一个压缩包，
发给朋友解压双击就能用（零命令行）。每张地图的清单先要通过 build_review.py 校验。
用法：python -X utf8 pack_review.py [--only=Cache,Vertigo] [--nozip]
  产物：build/_friend_import/_pkg/跑图收藏核对/（打包目录）和 dist/跑图收藏核对-YYYYMMDD.zip"""
import importlib.util
import json
import subprocess
import sys
import zipfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent            # tools/friend_import：清单和工具
PROJ = HERE.parent.parent
ROOT = r"D:\download\quark xiazai\CS2跑图(2)"      # 朋友的收藏（只读）
DATA = PROJ / "build" / "_friend_import"           # 预处理产物（缩略图 / HUD 摘图 / 聊天栏拼图，不入 git）
STAGE = DATA / "_pkg" / "跑图收藏核对"
TOP = "跑图收藏核对"
# 顺序 = 入口页里的顺序；optional = 标成「选看」（Mirage 用户已有自己的道具，先不急着核对）
ORDER = ["Ancient", "Anubis", "Cache", "Dust2", "Inferno", "Nuke", "Overpass", "Train", "Vertigo"]
OPTIONAL = ["Mirage"]
ONLY = set(sys.argv[1].split("=", 1)[1].split(",")) if any(a.startswith("--only=") for a in sys.argv[1:]) else None
NOZIP = "--nozip" in sys.argv[1:]

maps = json.loads((PROJ / "data" / "maps.json").read_text(encoding="utf-8"))

if STAGE.exists():   # 每次从头打包，免得上一次的缩略图留在里面
    import shutil
    shutil.rmtree(STAGE)
STAGE.mkdir(parents=True)


def manifest(map_name):
    p = HERE / f"manifest_{map_name.lower()}.py"
    if not p.is_file():
        return None
    spec = importlib.util.spec_from_file_location("manifest", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return p, m


rows = []
for name in ORDER + OPTIONAL:
    if ONLY and name not in ONLY:
        continue
    got = manifest(name)
    if got is None:
        print(f"[{name}] 没有清单，跳过")
        continue
    mpath, m = got
    key = m.MAP_KEY
    info = maps.get(key) or {}
    # 报点位置图：报点表画到雷达图上（朋友选起点/落点时对着看）
    radar_src = PROJ / info.get("radar", "")
    (STAGE / "radar").mkdir(parents=True, exist_ok=True)
    cal = [{"name": c["name"], "u": c.get("u"), "v": c.get("v")} for c in json.loads(
        (PROJ / "data" / "callouts.json").read_text(encoding="utf-8")).get(key, [])]
    cal_json = DATA / "_pkg" / f"_cal_{name}.json"
    cal_json.parent.mkdir(parents=True, exist_ok=True)
    cal_json.write_text(json.dumps(cal, ensure_ascii=False), encoding="utf-8")
    if radar_src.is_file() and cal:
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "radar_preview.py"), str(radar_src), str(cal_json),
                        str(STAGE / "radar" / f"{name}.jpg")], check=True)
    # 核对页（便携模式）+ 缩略图
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "build_review.py"), ROOT, str(mpath), str(STAGE),
                        f"核对页-{name}.html", f"--portable={STAGE}"], capture_output=True, text=True, encoding="utf-8")
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.exit(f"[{name}] 校验没过，打包中止")
    rows.append({"map": name, "cn": info.get("cn") or name, "n": len(m.ITEMS),
                 "flag": sum(1 for it in m.ITEMS if it["flags"]), "off": sum(1 for it in m.ITEMS if not it["include"]),
                 "optional": name in OPTIONAL})
    cal_json.unlink(missing_ok=True)
if not rows:
    sys.exit("一张地图的清单都没有")
# ── 入口页 ──
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


items = []
for r in rows:
    tag = " · 选看" if r["optional"] else ""
    note = ('<span class="note">（你已经录过 Mirage 的道具，这张先不急，有空再看）</span>' if r["optional"] else "")
    off = f"，{r['off']} 颗默认不导" if r["off"] else ""
    items.append(f'<a class="map" href="核对页-{r["map"]}.html"><span class="nm">{esc(r["cn"])}<small>{r["map"]}{tag}</small></span>'
                 f'<span class="num">{r["n"]} 颗道具<br><b>{r["flag"]}</b> 颗有疑问{off}</span>'
                 f'<span class="go">开始核对 →</span>{note}</a>')
total_n = sum(r["n"] for r in rows if not r["optional"])
total_f = sum(r["flag"] for r in rows if not r["optional"])
index = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>跑图收藏核对</title>
<style>
  :root {{ --bg:#15171c; --card:#1f232a; --line:#2e343d; --text:#e6e9ef; --dim:#9aa3b2; --accent:#6ea8fe; --warn:#f0b24a; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text); font:17px/1.65 "Microsoft YaHei","PingFang SC",system-ui,sans-serif; }}
  main {{ max-width:1100px; margin:0 auto; padding:28px 22px 80px; }}
  h1 {{ font-size:30px; margin:0 0 6px; }}
  .sub {{ color:var(--dim); margin:0 0 22px; }}
  .how {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 20px; margin-bottom:26px; }}
  .how ol {{ margin:6px 0 0; padding-left:24px; }}
  .how li {{ margin:4px 0; }}
  .how b {{ color:var(--warn); }}
  .map {{ display:flex; flex-wrap:wrap; align-items:center; gap:6px 18px; background:var(--card); border:1px solid var(--line); border-radius:12px;
          padding:14px 20px; margin:10px 0; color:var(--text); text-decoration:none; }}
  .map:hover {{ border-color:var(--accent); }}
  .map .nm {{ flex:1 1 260px; font-size:22px; font-weight:600; }}
  .map .nm small {{ color:var(--dim); font-size:14px; font-weight:400; margin-left:10px; }}
  .map .num {{ color:var(--dim); font-size:15px; text-align:right; }}
  .map .num b {{ color:var(--warn); font-size:17px; }}
  .map .go {{ color:var(--accent); white-space:nowrap; }}
  .map .note {{ flex-basis:100%; color:var(--dim); font-size:14px; }}
  .tip {{ color:var(--dim); font-size:15px; margin-top:22px; }}
</style></head>
<body><main>
<h1>跑图收藏核对</h1>
<p class="sub">你的跑图截图我整理成了道具条目，共 {len([r for r in rows if not r['optional']])} 张地图 {total_n} 颗，其中 {total_f} 颗有地方拿不准。麻烦你过一遍，改好导出发我就行。</p>
<div class="how"><b>怎么用（不用装任何东西）</b>
<ol>
<li>先把整个压缩包<b>解压出来</b>，再双击 <b>index.html</b>（用 Chrome 或 Edge 打开最好；不要在压缩包里直接点）。</li>
<li>每张地图点「开始核对」进去 → 默认只显示<b>有疑问</b>的，逐条看：说得对的勾「看过了，已确认」，不对的直接改。</li>
<li>然后点「全部」随手抽查几条；不想要的道具取消勾「导入这一颗」。</li>
<li>每张地图最后点<b>导出核对结果</b>，会得到一个「跑图收藏核对-地图名.json」。</li>
<li>把所有 json 发回来给我。改动会自动记在浏览器里，中途关掉不丢。</li>
</ol>
点图片可以放大；想看原图就先点页面上的「选择我的原图文件夹」，选你放跑图截图的那个总文件夹。</div>
{"".join(items)}
<p class="tip">打不开或者图片显示不出来：确认是把整个文件夹解压了（网页和 thumbs 文件夹要在一起），换 Chrome / Edge 再试。改了什么东西随时在「整体意见」里写一句。</p>
</main></body></html>
"""
(STAGE / "index.html").write_text(index, encoding="utf-8", newline="\n")

readme = f"""跑图收藏核对 · 使用说明
========================

一共 {len([r for r in rows if not r['optional']])} 张地图 {total_n} 颗道具（其中 {total_f} 颗有疑问），整理自你的跑图截图收藏。

怎么用（不用装任何东西）
1. 先把整个压缩包解压出来，再双击 index.html（用 Chrome 或 Edge 打开最好）。
   不要在压缩包里直接点开，也不要把网页单独拖出来——网页要和 thumbs 文件夹待在一起。
2. 每张地图点「开始核对」进去。默认只显示「有疑问」的：
   - 说得对的，勾「看过了，已确认」；
   - 不对的，直接在格子里改（阵营、起点、落点、键位/移动/投掷……）。
3. 点「全部」随手抽查几条。不想要的道具，取消勾选「导入这一颗」。
4. 每张地图最后点「导出核对结果」，会下载一个「跑图收藏核对-地图名.json」。
5. 把所有 json 文件发回来。

小提示
- 改动会自动记在浏览器里，中途关掉不会丢；换浏览器或清过缓存就会丢，所以最好一张地图一次做完就导出。
- 点图片可以放大。想看原图：先点页面上的「选择我的原图文件夹」，选你放跑图截图的那个总文件夹。
- 「报点位置图」能看到每个报点在雷达上的位置，选起点/落点时可以对着看。
- 有想整体说明的（比如「跑一步都记成走一步就行」），写在页面最上面的「整体意见」里。

各地图：{'、'.join(f"{r['cn']} {r['n']} 颗（疑问 {r['flag']}）{'［选看］' if r['optional'] else ''}" for r in rows)}
"""
(STAGE / "使用说明.txt").write_text(readme, encoding="utf-8-sig", newline="\r\n")

print(f"入口页和说明已生成 -> {STAGE}")
for r in rows:
    print(f"  {r['map']:<10} {r['cn']:<8} {r['n']:>4} 颗  疑问 {r['flag']:>3}  不导 {r['off']:>2}{'  （选看）' if r['optional'] else ''}")

if not NOZIP:
    (PROJ / "dist").mkdir(exist_ok=True)
    zp = PROJ / "dist" / f"跑图收藏核对-{date.today():%Y%m%d}.zip"
    n = 0
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(STAGE.rglob("*")):
            if p.is_file():
                zf.write(p, f"{TOP}/{p.relative_to(STAGE).as_posix()}", compress_type=zipfile.ZIP_STORED if p.suffix.lower() == ".jpg" else zipfile.ZIP_DEFLATED)
                n += 1
    print(f"压缩包：{zp}（{n} 个文件，{zp.stat().st_size / 1048576:.1f} MB）")
    with zipfile.ZipFile(zp) as zf:          # 回读校验一遍，顺便确认入口页在包里
        print("回读 CRC：", zf.testzip() or "全部正常", "｜入口页：", f"{TOP}/index.html" in zf.namelist())
