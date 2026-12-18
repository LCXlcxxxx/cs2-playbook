# CS2 Playbook — 开发会话工作手册（DEV.md）

> 硬约束在 AGENTS.md；进度台账 docs/PROGRESS.md（先读后写；历史行归档在 docs/PROGRESS-archive.md，只读）；查看器行为规格 docs/UI.md。
> 本手册收编散在提示词与会话记忆里的开发约定，新会话先读这页再动手。

## 1. Shell 铁律（历史事故沉淀）

- **cmd 多命令只用 `&` 连接，永不用分号**——`del a ; b` 的分号曾是参数分隔符，tools/pb.py 被整个误删过三次（最近一次 2026-10-04，靠 `__pycache__` 字节码侥幸重建）。
- **cmd 内联中文的 `python -c` / `node -e` 多行必断**（GBK 静默吞掉、无输出假象）：一律用 Write 写临时脚本文件，`python -X utf8` 执行后删除（项目惯例放 build/ 下 `_xxx.py`，用完即删）。
- `findstr` 查中文不可靠（GBK/UTF-8 编码错位、/A 等参数歧义）：中文 grep 用临时 python 脚本或 PowerShell `Get-Content -Encoding UTF8`。tools/g.py 是历史尝试，同样别依赖。
- Edit 工具报 "File has been modified since read" = 并行会话写盘：**重读再改，绝不硬覆盖**；PROGRESS.md 追加行前必须重读表尾。
- 大区间代码替换后必须立即 `node --check assets\js\app.js` + grep 关键声明 + 浏览器冒烟（I41 曾误吞 I38 后端块的教训）；改 .cmd/.bat 用纯 ASCII，echo 内容禁半角括号。

## 2. git 流程（R0 起）

- 本地仓库在项目根（`git init -b main`）；**远端 origin = GitHub 公开仓库（2026-10-27 起，宪法一.11 已由「永不 push」修订为允许开发会话 push——分发与协作开发用）**。git.exe 位置：`%LocalAppData%\Programs\Git\cmd\git.exe`（npmmirror 便携版 2.56，**未加入 PATH**——winget 在本机因 GitHub 直连失败不可用，Dev 会话用全路径调用）。
- 仓库级身份已配（不动全局）：`user.name=cs2-playbook-dev`、`user.email=cs2-playbook-dev@localhost`（占位）、`core.autocrlf=false`（防整库换行抖动污染 diff）。
- **远端与 Pages（2026-10-27）**：`origin = git@github.com:LCXlcxxxx/cs2-playbook.git`（公开仓库，SSH 形态）；在线版 = `https://lcxlcxxxx.github.io/cs2-playbook/`（main 分支根目录即站点——build/data.js 因此必须入库，fetch JSON 禁令不可破的根因之一）。**push 一律走 SSH：ssh.github.com:443 + 写权限 Deploy Key（私钥 `~/.ssh/id_ed25519`，`~/.ssh/config` 已配 github.com→ssh.github.com:443 映射）——HTTPS 经梯子上传必 HTTP 408 断（400MB 与 30MB 测试同炸，梯子 HTTPS 上传链路坏；GET/API 正常），别再走 HTTPS 推**；API/网页走梯子代理 `http://127.0.0.1:11888`（端口跟随梯子，梯子端口变了我来改）。push 前提：工作区 clean、台账已记。
- **提交规范**：每迭代 = 改动 + PROGRESS.md 台账行 + 一条 git 提交，信息格式 `ITER-Ixx: 摘要` 或 `Rx: 摘要`。大改前先做基线提交，保证重构本身可回滚。
- **并行规则（R1-D 后终态）**：五个 UI 域文件（pb-list/pb-detail/pb-tactics/pb-editor/pb-sortdesk）可各认领一个并行；**pb-core/pb-data/pb-sync/app.js 四个共享文件、index.html、style.css（单文件共享）与 pb.py 改动仍一律串行**（等前一会话台账入账且 `git status` 干净再动手）。app.js 瘦壳仅 334 行，动它的场景（新键盘钩子/新路由分支）天然少——「app.js 串行」实质已收敛为「共享文件串行」，无需专门解除。
- 不入库（.gitignore）：`dist/`、`build/`、`*.bak`、`*.zip`、`__pycache__/`、`cookies.txt`、`tools/_test*`；media/ 内容图入库（可回滚）；**文件夹批量录入/ 原图不入库（2026-10-28 用户定稿：素材录完即弃——原图几 MB/张、正式压缩图已在 media/，留底只膨胀无收益；仅 README 与占位说明入库）**。
- **红线**：git 只存在于开发会话；任何面向使用者的文档/界面/说明不得出现 git 字样。

## 3. 模块边界与并行开发（R1-B 拆分后）

assets/js/ 十一文件加载序（index.html 同序，禁 ES module——file:// CORS）：**pb-core → pb-data → pb-filter → pb-sync → pb-bridge → pb-list → pb-detail → pb-tactics → pb-editor → pb-sortdesk → app.js**。全部普通 script 共享全局作用域，原函数名未改；`window.PB` 仅作登记（PB.files）与共享 state 宿主（PB.state 指向同一 state 对象，诊断用）。

| 文件 | 行数 | 职责 |
| --- | --- | --- |
| pb-core.js | ~220 | $/$$、常量表（TYPE_INFO/PHASE_*/BASE_SLOTS…）、state 单仓、toast、存储键、moveExtra/favs、throwBadge 族、地图排序 |
| pb-data.js | ~255 | dumpEntryMd/parseEntryMd、dumpTacticMd/parseTacticMd/flowVal、难度三档（DIFF_*/diffEnum/徽章） |
| pb-sync.js | ~1460 | I19 引擎：覆盖层/搁置区/补写、FS Access 写盘族、图片 idb/压缩、朋友修改回流、resetLocalEdits |
| pb-filter.js | ~200 | hayOf/报点匹配/pinOrCallout/FILTER_CHIPS/entryMatch/拼音/难度语法 |
| pb-list.js | ~330 | 列表分组/行渲染/sets 折叠/详情导航入口/I49 锚点导航 |
| pb-detail.js | ~335 | 翻图面板/entryCard/lightbox |
| pb-tactics.js | ~935 | 报点地图卡/钻取/💥道具图层/✏️调点/🕒时间轴/tacticCard/jumpToEntry |
| pb-editor.js | ~1480 | 条目编辑器/选点弹窗/⚙ 设置弹层/战术板编辑器/报点编辑器 |
| pb-sortdesk.js | ~940 | 录入分拣台全部 + I52 文件名识别（guessFromName/nameSpotDict/applyNameGuess） |
| pb-bridge.js | ~230 | I53 本地直连层：探测 tools/pb_app.py、虚拟目录句柄（模拟 FS Access API）、顶栏 ⚡ 徽标 || app.js | 334 | init/boot/render 路由壳/全局键盘 onKey |

**并行开发评估**：pb-list / pb-detail / pb-tactics / pb-editor / pb-sortdesk 五个 UI 域文件互不修改对方，可各认领一个并行（跨文件只读引用是安全的）；**pb-core（人人引用的常量与 state）、pb-data（双端对称契约）、pb-sync（被编辑器/列表调用的 I19 引擎）、pb-bridge（I53 本地直连层，改它会动 rootDirHandle/rootPerm 语义）、app.js（render 路由+boot+全局键盘）五个共享文件改动仍需串行**。任何模块新增顶层 const/let 时注意加载序（先定义后执行的只有顶层语句；函数体运行时解析无此限制）。

### 3.1 本地直连（I53）——文件读写的两条路径

浏览器原生 File System Access API 的授权会在浏览器/电脑重启后失效（这是 Chrome 的硬限制，file:// 下无法规避）。因此项目提供第二条路径：

| | 浏览器授权（双击 index.html） | 桌面版 exe（双击 CS2道具速查.exe） |
| --- | --- | --- |
| 启动 | 双击 index.html | exe → 托盘 GO 图标 + 应用窗口 |
| 授权 | 每次重启浏览器要重新点「允许」 | **零授权**（服务直接读写磁盘） |
| 地址 | `file:///.../index.html` | `http://127.0.0.1:PORT/index.html#pb-bridge=PORT:TOKEN` |
| 关窗口 | 页面结束 | **服务继续**；双击托盘图标重开；右键菜单「退出」才结束 |
| 前端接管 | `rootDirHandle` = 真实 FS 句柄 | `rootDirHandle` = **虚拟句柄**（pb-bridge.js） |
| 发布包 | 是（纯只读） | 是（I58 起 exe 随包） |

桌面版要点（I58）：
- 入口 `tools/pb_tray.py`：`Service` 复用 `pb_app.Handler/BridgeState`，`serve_forever` 跑后台线程，主线程 `pystray`。
- **根目录解析**：打包后从 `sys.executable` 所在目录起，**先看本目录有无 index.html，没有就向上找 3 层**——这样 exe 放项目根或 `dist/` 都能用（踩过：一开始只认 exe 目录，在 dist/ 下就找不到项目）。
- **http:// 模式**：`pb_app` 新增 `_serve_static`（只读、限项目内、禁目录穿越、不暴露 `.py`/`.pb-*`）；页面走同源请求，不再需要 CORS。
- 单实例：`find_running()` 读 `.pb-bridge-token` 并 ping 通才认为已有实例，随后只唤起窗口（`bring_to_front`），不起第二个进程。
- 托盘菜单：打开窗口 / 重新加载 / 打开数据文件夹 / 退出；退出走 `svc.stop()` 再 `os._exit`（否则留下过期端口文件）。
- 诊断日志写 `build/_tray.log`（`--noconsole` 下看不到异常，靠它排查）。
- 打包：`python tools\build_exe.py` → `dist\CS2道具速查.exe`（约 15MB，图标由 PIL 现画）。**exe 不入 git**（`.gitignore` 已排除），但 `pb pack` 会把它带进发布包（连同 `data/`、`tactics/`，因为 http 模式需要静态源）。

实现要点（改这块前必读）：
- `tools/pb_app.py` 只监听 127.0.0.1，**所有请求校验 `X-PB-Token`**（无 token 403），路径经白名单（`data/ media/ tactics/ build/ 文件夹批量录入/`）+ 归一化，禁止越界；写盘走 `.pb-tmp` 原子替换。
- **单实例 + 稳定令牌（I53b，用户实测「F5 刷新又要授权」后修的）**：
  - 端口固定 **18123**（`DEFAULT_PORT`），`_SingleInstanceServer.allow_reuse_address = False`——否则 Windows 会允许两个进程绑同一端口，重复双击启动器就会出现两个服务抢写文件。
  - 拼端口前先 `_instance_alive()` 探活；已有人跑就只补写端口/令牌文件后静默退出（启动器靠这两个文件开窗）。
  - 令牌**跨启动复用**：`--token` → 沿用 `.pb-bridge-token` → 都没有才新建。**绝不能在退出时删令牌文件**，否则下个实例换新令牌，页面手里那份就作废了。
  - 端口文件在退出时删除（每个实例重写即可），令牌文件保留。
- 端口与令牌写在 `<root>/.pb-bridge-port` / `.pb-bridge-token`（`.gitignore` 已排除），启动器把它们塞进 URL hash（`#pb-bridge=PORT:TOKEN`）。
- **`removeEntry` 必须透传 `recursive`**（I55）：前端 `removeEntry(name, {recursive:true})` → `/api/fs/remove?...&recursive=1` → 服务端 `shutil.rmtree`。归档流程（素材池 → 已录入）是「先复制到已录入、再整目录删源」，早期服务端只做 `rmdir`（仅空目录），源目录里有原图时必然失败、界面报「文件可能被占用」，而图其实已经复制成功。
- **虚拟句柄要按真实 API 语义实现**：`r54` 之前的 mock 句柄在 `removeEntry` 里无脑 `subs.delete(n)`，所以回归用例一直没暴露上面的 bug——涉及桥接层的用例必须打真服务（见 `bridge_smoke.py`）。
- **直连模式下不得跑原生「刷新授权」那套（I61，用户实测「68 条修改待写入文件」）**：`initRootHandle()` / `initFsHandle()` 开头必须先判 `bridgeOwnsFiles()`（= `PB_BRIDGE.available`）。直连时项目文件夹就是虚拟句柄；原生逻辑会拿 IndexedDB 里的句柄（直连下是 null）把它顶掉、`rootPerm` 掉回 `none`。分拣台 `sortImportAll` 开头正好调 `initRootHandle()`——所以直连下**导入永远只进浏览器暂存**，且这一页之后所有写盘静默失效（⚡ 徽标仍是绿的，零提示），直到刷新。**今后新增任何「刷新权限 / 重新关联」类入口，一律先过 `bridgeOwnsFiles()`。**
- **虚拟句柄必须实现 `queryPermission` / `requestPermission`（恒返回 `"granted"`）**：既有写盘链路动笔前会探测授权，缺这两个方法时 `writeCalloutsFileNow` 直接抛错——报点自动保存在直连下静默失效。
- **退役只认已写盘的暂存（I61）**：`retireStaleOverrides` 三段（条目/报点/战术板）都带 `written === true` 守卫。没写盘的修改并不在新 build 里，按 `builtAt ≥ savedAt` 退役等于把用户没落盘的录入从列表里抹掉（与上一条叠加 = 用户看到的「录过但没有了」）。因此**每条写盘路径都必须如实记 `written`**（写成功才置 true）；`syncAllPending` 补写图片后要把 `ov.added`（不只 `ov.edited`）和内存条目的 `idb:` 路径一并改回 `media/`。
- **退役前先比内容（I63，用户 2026-12-13 定稿「一致的直接清掉，只有真对不上才搁置并提醒」）**：`retireStaleOverrides` 对每条「已写盘 + builtAt ≥ savedAt」的暂存先过 `entryCopyInFile / tacticCopyInFile / calloutsTakenOver`——**副本是子集口径**：副本写了的每一项都要与 data.js 一致才算「文件已收录」（直接删暂存、不计数）；文件后来多出来的字段不算冲突；空白 ≈ 没写；集合类字段（`CMP_SET_KEYS`：标签/阶段/报点/战术包/关联/目标/引用/别名）不分先后；数字保留 6 位小数再比。**不一致才进搁置区并计数**，函数返回值与顶栏徽标都只算「真对不上」的条数。末尾 `sweepRetiredIdentical()` 把搁置区里与当前 data.js 一致的旧记录清掉（老版本留下的一批「已搁置」靠这一步一次性消失）。**新增不写进 .md 的派生字段必须加进 `CMP_SKIP_KEYS`**，否则每次 build 都会把所有暂存误判成「对不上」。战术板副本有两种正文形态：编辑器存的 `body` 原文（按 `tacticSections` 切成节再比，与 pb.py 同规则）、页面内保存（划动线等）存的构建产物 `sections`。**缺省值当没写（I70）**：报点的 `scale=1` 是缺省倍数，`cmpMismatch` 里直接跳过——副本写 1、文件里没写这个字段不算「对不上」（写盘时 1 仍显式落盘，为的是盖掉文件里的旧倍数）。
- **`editableCalloutsFor` 回退到内置数据时必须深拷贝（I70 顺手修，2026-12-18 实证的老隐患）**：此前是 `.slice()` 浅拷贝——只换了数组，元素还是 `data.callouts` 里的原对象。某张图在本次会话里**第一次**被改时（还没有覆盖层），挪位置/改倍数会直接写到 `data.callouts` 上：内存里的磁盘基线被污染，而 `calloutsTakenOver` 对账正是拿它当「文件侧」来比（I70 用例断言 `fileScale` 时抓到：没写盘的 data.js 对象上凭空出现 `scale: 1.6`）。现在回退分支走 `JSON.parse(JSON.stringify(...))`。**纪律：从构建产物（`data.*`）取「可编辑副本」一律深拷贝，改任何字段前先问「这个对象是不是 data 里的原对象」。**
- **战术板正文两形态必须互推（I64，2026-12-13 做 I63 时实证的老 bug）**：页面里正文有两种形态——编辑器/读盘拿到的是 `body` 原文，构建产物（data.js）只有按 `##` 切好的 `sections`（**没有 `body`**）。互推函数只在 pb-data.js 一处：`tacticSections(body)`（与 pb.py 同规则）/ `sectionsToBody(sections)` / `tacticBodyOf(t)`。三条纪律：① **`writeTacticFile` 收到没带 `body` 的对象（页面内保存：划动线、清除动线）时只换 frontmatter，正文以文件里现有的原文为准**（读不到文件才用节还原）——此前直接 `dumpTacticMd(board)`，`(t.body || "")` 写回空正文，**文件里的 `##` 要点被清空**，而界面当时还显示着旧节、下次 build 后才发现；`body === ""` 是「明确清空」照写，`undefined` 才是「没带」。② `applyTacticOverrides` 对带 `body` 的副本用 `tacticSections(body)` 重切 `sections`——卡片恒渲染 `sections`，此前新建板 / 改完正文要等下次 build 才显示。③ 编辑器正文框用 `tacticBodyOf(t)` 填——没关联文件夹时此前是空的。④ 页面内保存（`pb-tactics.js` 划线 / 清除动线两处）写盘成功后必须 `markTacticWritten(board.id)` 记帐——此前漏了，划完线顶栏一直挂「待写入」，下次开机还重复写一遍。**今后凡是把页面里的板对象写回文件，一律走 `writeTacticFile`，不要自己拼 `dumpTacticMd`。**
- **hash 里的令牌必须保留**（I53b 的关键教训）：早期版本探测成功后 `history.replaceState` 把 hash 抹掉了，结果用户按 F5 就找不到服务、退回浏览器授权。现在保留 hash，另把配置存 `localStorage['pb-bridge-cfg']` 兜底——无 hash 直接打开 index.html 也能靠它恢复并补回 hash。
- **心跳**：页面每 20 秒 ping 一次，窗口开着服务就不会因空闲退出；连续 3 次失败才判定断开，顶栏 ⚡ 变琥珀色「重连」，点一下 `bridgeReconnect()` 立刻重连。
- `bridgeAttach()` 把虚拟根句柄赋给 `rootDirHandle`、`rootPerm="ready"`，`fsHandle` 指向 `data/callouts.json` 虚拟句柄、`fsStatus="ready"`——**既有 50 多处调用一行未改**。
- `autoSyncOnBoot()` 在直连生效时**跳过** `initRootHandle()`，否则会把 rootPerm 打回 none（踩过）。
- CORS：file:// 页面的 `Origin` 是字符串 `"null"`，服务端必须原样回显（踩过）。
- 启动器 bat 的等待用**普通 goto 循环 + `set /p`**：`enabledelayedexpansion` 里 `set /p` 赋值的变量在块内用 `if defined` 判断会失效，踩过。
- 安全边界=本机。若将来要跨机共享，必须重做鉴权（当前令牌只防本机其它页面误用）。

## 4. 字段收口纪律（R1-C 起）

字段知识单一真相源 = tools/pb.py 的 `FIELD_REGISTRY`（entry/tactic 两节；键/类型/required/enum[值+中文名]/default/dump_order/dump_empty_array/import_merge/lint 规则名/cn）。build 注入 `window.PLAYBOOK.SCHEMA`，JS 侧经 pb-core 的 `schemaEnumPairs/schemaEnumValues/schemaImportMergeKeys` 消费（SCHEMA 缺失 warn 一次回落内置兜底）。

- **加字段 = 改 pb.py 注册表 + 必要 UI 特化**（如 chips 输入、难度 Radio、报点选择器这类特化交互留在编辑器原样）；dump 键序、new 模板、导入净化与合并清单、编辑器选项随注册表自动跟随。
- **JS 侧禁止再新增硬编码字段数组**——提交前 grep 自查：`pb-editor.js/pb-sync.js/pb-data.js` 内不得出现新的 `["title", "oneline", ...]` 式字段清单或 `["lmb", "左键"]` 式枚举字面量（现有：I34 表单校准 FIELDS=UI 特化保留、分拣台短标签 select=UI 特化保留、throwBadge/PHASE_CN 等中文显示表=显示层契约）。**I65：移动/投掷的内置选项字面量全部收口到 pb-core.js（`MOVE_DEFAULTS` / `ACTION_DEFAULTS`），pb-editor / pb-sortdesk 不再各留一份 fallback。**
- lint 规则两类：`enum_check: True` 的标量枚举由通用循环驱动；跨字段/内容级规则（id_pattern、source_kind、sets_shapes、pin_uv、timeline_steps 等）以 rule id 记录在字段 `lint` 键，实现在 lint() 内——改规则文案必须先跑 tools/tests/lint_fixtures.py 快照对比。

## 5. 迭代五步清单（缺一不可）

① 规范 delta（涉及 AGENTS/UI/DEV 的先改文档）→ ② 代码 → ③ 验收（`pb lint` 0 ERROR + `pb test` 全绿 + 关键页像素比对 0 diff）→ ④ PROGRESS.md 台账行 → ⑤ git 提交。

## 6. 测试坑清单（浏览器自动化，血泪沉淀）

- **IAB（内置浏览器）goto 不支持 file://**：功能测试用项目根 `python -m http.server 8642` 当载体（应用本身零服务器依赖）；视口/像素级验收用 %TEMP% 下独立安装的 headless playwright（IAB 无视口控制）。
- **playwright evaluate 是隔离世界**：页面顶层变量/函数（state、dumpEntryMd、rootPerm…）读不到；stub（mock 句柄/权限旗标）必须用 `<script>` 标签注入主世界，结果写 `document.documentElement.dataset` 再读回。localStorage 在隔离世界可直接读写。
- **locator.press 不派发按键**：键盘事件一律 evaluate 派发 `new KeyboardEvent("keydown", {key:"Enter", bubbles:true})`；真实用户键盘不受影响。
- **locator.click / 顶栏 cua 坐标点击偶发 actionability 永超时**（force 也超时）：用主世界 `el.click()` 或页面中段 cua 坐标。
- **tab.reload() 有竞态且同 URL 命中内存缓存**：改完代码必须 `pb build`（自动 bump ?v=）后 `tabs.new()` 开新标签页；IAB 标签页会被环境跨轮回收（`tabs.list()` 变空属正常，重建即可）。
- **toast 的 DOM 是 `#toast`（id）不是 `.toast` 类**——此前多轮断言读 null 的真因。
- **合成 click 会把已激活的过滤再点关**：断言前先核对当前过滤状态（探针沿链四点复验再下结论）。
- J/K 高亮步进按 **entryRows 数据序**（≠ DOM 分组序）；列表行选择器是 `.entry-row`（button）不是 `.card`；地图切换控件是 `#map-filter`；默认 Tab=战术板。**I62 后套装默认展开：列表首行 / 墙首卡片是套装成员，不等于 `entryRows[0]`**——用例别假设「第一个就是数据序第一条」，按它自己的下标算（`r3l2_lb` 踩过）；`moveListHighlight` 会跳过被收起套装里的条目（`listHiddenIds`）。
- 行内交互元素（fav-btn / diffbtn 等）是 span 不是嵌套 button（entry-row 本身是 button），行 click handler 里 `closest` 命中即 return，不 stopPropagation。
- mock FS 句柄必须实现真实 API 形态（`.entries()` async generator、`h.kind="directory"`、getFile 返回真 File/Blob）；异步渲染后断言前等 300ms；测试残留先怀疑再怀疑代码（localStorage 键：pb-entries-v1 / pb-tactics-v1 / pb-callouts-v2 / pb-retired-v1 / pb-favs / pb-map-order / pb-sort-map / pb-sort-draft-v1 / pb-move-extra / pb-move-prefs）。
- Chrome 对 flex 项 `margin-left: auto` 的 getComputedStyle 返回 used value（0px）而非 "auto"——断言样式请查样式表规则（document.styleSheets.cssRules）而非计算样式。
- 列表分组头（.list-group-head）与行（.entry-row）是**平级兄弟**不是容器包裹——「某组首行」= 文档序下一个 .entry-row，不是组头.nextElementSibling.querySelectorAll。
- 测试用例必须自建状态（自己 goto + 切 Tab）并按显式注册表排序——按函数名字母序执行时，靠前用例遗留状态会污染后续全部断言（R1-A 首跑 4/16 的真因）。
- **`bridge_smoke` 跑在隔离沙箱根目录（I61）**：`_make_scratch()` 把 index/assets/data/build/data.js 复制到临时目录再起服务。早期直接拿项目根当 `--root`——测试服务一启动就把用户的 `.pb-bridge-port` 覆盖成随机端口，收尾又把它删掉：用户下次双击 exe 找不到正在跑的实例，会起第二个服务、换端口换源。**测试代码永远不许读写用户项目里的 `.pb-bridge-port` / `.pb-bridge-token`**；会真写盘的用例（分拣台导入、报点保存）只能在沙箱里跑。
- **修 bug 的回归用例要做「撤掉修复必须失败」的反向验证**：I61 两个守卫各自撤掉后对应用例失败，才证明用例真拦得住——只跑绿不跑红等于没测（I53–I60 的直连用例全是绿的，却整整八轮没发现导入不落盘）。
- **排查「数据没保存」先对三样东西**：顶栏徽标计数、磁盘文件修改时间、素材池文件夹时间。I61 就是靠「素材已归档（16:08）但条目文件没动」定位到导入链路的——归档走的是池扫描时抓到的句柄，写条目走的是被顶掉的 `rootDirHandle`。
- **「对账」类逻辑必须拿真实文件全量比对验证（I63）**：比较器单测只能覆盖手写夹具；真实文件里有带引号的标题、多值目标、空数组、派生字段、`##` 分节正文等形态，手写夹具想不到。`i63_retire_identical` 把 `data/entries` 与 `tactics` 的**全部文件**读进来逐个过比较器（当前 145 + 8），`bridge_smoke` 再走一遍用户原场景（直连导入落盘 → 沙箱里真跑 `pb build` → 重开页面 → 搁置区必须为空、徽标不亮）。假阴性只在用户机器上暴露 = 没测。
- **测试夹具必须是「真实数据形态」，别顺手给夹具补字段（I64）**：R3-L8 划线用例的板是手写的 `{ ..., body: '## 测试' }`——带了 `body`，而真实的构建产物**没有** `body`。于是「页面内保存清空文件要点」这个数据丢失 bug 从 2026-10-27 一直潜伏到 2026-12-13。造夹具优先从 `PLAYBOOK`（真实构建产物）里取，或用 `parseTacticMd(文件原文)`；要手写就先 `Object.keys` 对一下真实对象的键。涉及写盘的用例要**读回文件内容断言**（桩文件系统捕获 `createWritable().write` 的文本，或端到端里直接读沙箱文件），只断言「覆盖层里有」等于没测写盘。
- **枚举/词表的用例要拿「用户真会写的词」逐个过（I65）**：R3-L14 关键词表的「蹲」只认「蹲投」两个字，用户实际写的是「蹲下左键直投」——识别不到只能手动改，潜伏到 2026-12-13 才被用户报出来。词表类功能加用例时，把日常说法的变体列全（蹲下/蹲投/蹲着、静步W/静步/Shift+W、蹲跳投），别只测当初写代码时想到的那一个。**下拉框类用例要测「当前值不在选项里」**：`<select>` 找不到当前值会静默选中第一项，保存即改数据。
- **给报点文件句柄 `fsHandle` 装桩，必须在打开报点编辑器之后（I70）**：`calloutEditor()` 一创建就跑一次 `initFsHandle()`，无桥接的测试页里它把句柄清成 null、`fsStatus` 置 `need-link`——先装的桩被静默顶掉，`writeCalloutsFileNow` 直接 `return false`，桩文件里什么都没写（首跑 `KeyError: 'scale'` 的真因，表面看像「scale 没进文件」）。顺序：开编辑器 → `page.wait_for_function("() => fsStatus !== 'init'")` → 再装桩 → 再改报点。
- **`page.mouse` 用的是视口坐标，目标可能被别的东西盖住（I70）**：套件默认视口 1280×720，右下角的固定提示栏 `#footer`（`position: fixed`）会盖住靠近地图下沿的标签，写死「拖第一个标签的手柄」点了个空、`--cs` 纹丝不动（功能本身没坏——先用独立脚本在 1440×2560 下复现通过才定位到是测试条件）。拖拽类用例按真人手势选目标：`elementFromPoint` 确认那个点命中的就是要抓的元素（先指到标签本体让它浮到最前，再 `elementFromPoint` 手柄），挑不到就换下一个，别假设「第一个拿得到」。
- **`page.fill` 别往 `type=number` 框里灌字母（I70 实测）**：抛 `Cannot type text into input[type=number]`（`abc` / `1.2x` / `e` / `-` 全抛）；真人键盘同样打不进（打 `ab1` 只剩 `1`）。要测「非法输入」就用 evaluate 设 `value` 再派发 `change`，断言它等同留空。

## 7. 工具参考（开发会话专用）

```bat
tools\pb.cmd lint                    :: 校验（0 ERROR 才能过 bat；WARN 不拦）
tools\pb.cmd build                   :: 校验 + build/data.js + build/report.md + index.html ?v= 自动递增
tools\pb.cmd pack                    :: 同 build + 生成 dist/cs2-playbook-YYYYMMDD.zip
tools\pb.cmd new utility <id> --side T --type smoke --map de_mirage   :: 条目模板
tools\pb.cmd new tactic <id> --side T                                 :: 战术板模板
tools\pb.cmd shots <目录> --id <id> [--dry-run]                       :: 截图归位（只复制不搬动，覆盖前存 .bak；认不出的按 mtime 配给 --id）
tools\pb.cmd verify <id> [--broken]   :: CLI 标记实测（网页编辑器可替代）
tools\pb.cmd migrate-difficulty       :: I51 一次性迁移（难度 1-5 → easy/normal/hard，每文件 .bak，幂等）
tools\pb.cmd test                     :: R1-A 回归套件（playwright 可选依赖，缺失时优雅跳过）
tools\pb.cmd report                   :: 内容看板（缺图/draft/套装统计）
python tools\pb_app.py --root . --port 18777   :: I53 直连服务前台调试（Ctrl+C 停）
```

- **回归套件**（tools/tests/）：用例清单以 `run_tests.py` 的 CASES 注册表为准（当前 55 项，加上末尾自动调用的直连端到端 `bridge_smoke` 共 56；I61 归档守卫 / I62 唯一显示 / I63 一致即清 / I64 战术板正文 / I65 枚举收敛与移动方式管理 / I52 文件名识别（含 I65 词表）/ I53 直连虚拟句柄在末段）+ 两视口三页像素比对。基线在 `tools/tests/baseline/`（入库），产物在 `build/_tests/`（不入库）。**改了行为（UI.md 规格）→ 删 baseline 对应 png 重跑一遍生成新基线，再跑一遍确认确定性**；纯重构（R1-B/C/D）不许动基线。
- **I53/I61 端到端**在 `tools/tests/bridge_smoke.py`，由 `run_tests.py` 末尾自动调用（起真服务 + 真 http://127.0.0.1 页面〔桌面版同款〕+ file:// 页面，约 30–40 秒）；也可单独 `python -X utf8 tools\tests\bridge_smoke.py`。**随机端口 + 显式 `--token` + 隔离沙箱根目录**，与用户正在跑的桌面版零交集（I54：复用默认端口时，用户开着服务会导致新进程端口冲突退出、读到残留旧 token、全部 403 而被静默跳过；I61：早期还会覆盖/删除用户的端口文件）。覆盖面：API 往返与越界拒绝、递归删除、单实例探活、静态服务与 SVG MIME、页面接管、**直连下分拣台导入必须落盘并归档、报点自动保存走直连、补写图片改路径、刷新不归档未写盘修改、徽标自愈**（I61）、**重建数据后重开不搁置已落盘副本、不亮徽标**（I63：沙箱里复制一份 `tools/pb.py` 真跑 `pb build`，再重开同一浏览器配置）、**页面内保存（划动线）不清空文件里的要点正文**（I64）、F5 续连、断线可重连。
- 真实 playwright 的 evaluate 在**主世界**（与 IAB 隔离世界相反）——stub 可直接赋值顶层 let（rootPerm/rootDirHandle）；IAB 的 script 注入套路在真实 playwright 不需要。

- `build/report.md`：缺图清单、draft/verified 统计、战术包（sets）统计、拼音索引、问题清单。
- 「同步并打包.bat」= build + pack，使用者的唯一入口；开发会话验证 bat 直接 `call "同步并打包.bat"`。
- 双端对称纪律：投法徽章/枚举/中文表在 pb.py 与 app.js 各一份，**改一处必须 grep 另一处**；I65 起由 `i65_throw_enum` 用例逐组合比对（pb.py `ENUMS` ↔ 页面 `SCHEMA` 的值集合、`throw_badge()` ↔ `throwBadge()` 的输出），不再靠人眼。**移动方式默认显示名有三处**：pb.py `FIELD_REGISTRY.entry.move.enum` 的中文（→ SCHEMA）、pb.py `BADGE_MOVE`（→ data.js 的 `throw_badge`）、pb-core.js `MOVE_DEFAULTS`（→ 徽章 / 两个下拉 / ⚙ 列表）——三处必须同串。mdScalar/mdKey 与 pb.py dump_doc/dkey 同理（字典键引号规则以读端 _KEY_RE 裸键白名单为准）。
- **移动方式的改名/隐藏是浏览器级偏好（I65）**：存 `localStorage['pb-move-prefs']` = `{ names: {值: 显示名}, hidden: [值] }`，只改显示不改值。`moveName(v)` 是唯一的取名入口（偏好 → 默认 → 原值），`moveChoices()` 是编辑器与分拣台共用的选项入口（过滤 hidden、追加 `pb-move-extra` 自定义项）。data.js 里的 `throw_badge` 是 pb.py 按默认名算的，所以开机 `refreshThrowBadges()` 用当前名字重算一遍（app.js init，在 `diskEntries` 快照前），⚙ 里改完也调它 + `render()`。**发布包里的徽章仍是 pb.py 的默认名**——用户想让朋友的包也用新名字，得改默认名（上面三处）。内置项被隐藏后条目照常显示；编辑器下拉对「条目正在用但已不在选项里」的值会补一项标「已隐藏」，否则 `<select>` 会静默落到第一项、保存时把 move 改掉（I65 之前删自定义项就有这个坑）。
- **枚举收紧后的旧值归一（I65）**：`normalizeThrow(obj)` 原地把 `action: crouch-jump` 改成 `jump`（move 原是原地时改蹲下）、`move: shift` 改成 `shift-w`。必须在**三个入口**都做，少一个就会出事：① `entryOverrides()` 读到即改并写回——否则补写会把旧值写回文件（lint 报枚举非法卡 build），I63 对账也会把它误判成「对不上」；② 分拣台 `restoreSortDraft`——草稿行里的旧值会原样导入；③ `sanitizeImportEntry`——朋友的旧修改包。今后再删/改枚举值，照这三处走。

## 8. 环境速查（2026-10 现状）

- Python 3.12：`%LocalAppData%\Programs\Python\Python312`；多命令 python 一律加 `-X utf8`。
- git：npmmirror 便携版 2.56，`%LocalAppData%\Programs\Git\cmd\git.exe`（未入 PATH；winget 下载源在本机连不上 GitHub、装包走 npmmirror 镜像）。**GitHub 通道（2026-10-27 实测）：API/网页走梯子代理 127.0.0.1:11888 可用；HTTPS push 不可用（经梯子上传必 408，与大小无关）；push/clone 走 SSH ssh.github.com:443 直连（部署密钥，实测 2.6MiB/s 稳定）**。
- ffmpeg：pip 的 imageio-ffmpeg 自带二进制（harvest.py 的 find_ffmpeg 已内置回退）；中文标注字体 simhei.ttf 在项目根。
- yt-dlp：pip 装；B 站未登录可拉 1080P30（仅 4K/1080P60 要会员）；竖屏视频分辨率判定用 `width<=1920`。
- AutoHotkey v2：`%LocalAppData%\Programs\AutoHotkey\v2`（pin.bat 已探测此路径）。
