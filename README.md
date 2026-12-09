# CS2 Playbook — 道具速查与战术板

CS2 游戏中快速查看道具点位与默认打法的副屏工具。

- **在线版（GitHub Pages，免下载浏览器直接开）**：https://lcxlcxxxx.github.io/cs2-playbook/
- 项目规范（最高约束）：[AGENTS.md](AGENTS.md)
- 开发计划（分期任务与技术要点）：[docs/BUILD_PLAN.md](docs/BUILD_PLAN.md)
- 迭代开发包（查看器功能迭代）：[docs/iterations/](docs/iterations/)

## 日常使用（零命令行）

1. **双击「CS2道具速查.exe」**（推荐）——任务栏出现 **GO** 小图标并自动弹出独立窗口（没有地址栏）；**关掉窗口不会退出**，双击图标随时重开，右键图标「退出」才结束；改完直接存盘，**不用点任何授权**。
2. **看道具**：道具 Tab 列表点行进详情（←/→ 切换上/下一条）。
3. **改内容**：详情页点「编辑」改字段/传图片/标记已实测。
4. **批量录入**：道具 Tab →「📥 分拣台」。截图按「子文件夹=地图中文名」放进「文件夹批量录入」，**文件名按 `阵营 起点+动词+目标，投法` 起名**（如 `CT 书房架A连接单向烟，原地左键直投`），分拣台会自动填好阵营/起点/目标，核对即可。
5. **同步打包**：双击根目录 **「同步并打包.bat」** —— 把改动固化进项目数据并刷新 dist 发布包（含桌面版 exe）。

> 没装 exe / 想用浏览器：直接双击 `index.html` 只读查看；或双击「一键启动.bat」（Python 兜底启动，同样免授权）。

## 开发者

从 GitHub 克隆本仓库接手开发：先读 [AGENTS.md](AGENTS.md)（项目宪法，硬约束与数据模型）与 [docs/DEV.md](docs/DEV.md)（开发手册：环境、git 流程、测试坑）；内容/代码改动遵循「每迭代 = 改动 + 台账行 + 一条提交」。本仓库 main 分支根目录同时是 GitHub Pages 站点，`build/data.js` 必须入库。

命令行工具（开发会话用，使用者无需接触）：

```bat
tools\pb.cmd lint                :: 校验数据
tools\pb.cmd build               :: 校验 + 生成 build/data.js + report.md
tools\pb.cmd new utility <id> --side T --type smoke     :: 新条目模板
tools\pb.cmd shots <截图目录> --id <id> --dry-run        :: 截图归位
tools\pb.cmd verify <id>         :: 实测转 verified / --broken 标记失效
tools\pb.cmd pack                :: 生成发布包 dist/cs2-playbook-YYYYMMDD.zip
python tools\harvest.py <B站URL或本地视频> --map de_mirage   :: 视频抽帧流水线
```

- 改了 `data/`、`tactics/` 或前端代码后：`pb build`（数据）+ 递增 index.html 的 `?v=`
  （前端防缓存）。
- 迭代开发流程见 docs/iterations/ 下的 ITER-*.md。
