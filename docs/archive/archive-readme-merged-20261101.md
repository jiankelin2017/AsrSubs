> 已废弃，见 ../guides/guide-release.md、../reference/reference-release-notes.md。
> 归档日期：2026-11-05 | 状态：Deprecated | 维护人：Jian | 主目录不再保留。
> 废弃原因：全篇 v4.8.18，引用的安装包不存在；仅发布流程骨架有保留价值且已并入新文档。本文仅作历史史料，不得作为当前结论或操作依据。

# AsrSubs 整合包（2026-10-31 整理版）

> 本目录是项目的**唯一源码与文档集散地**。运行时（engine / 模型 / 数据）不在这里。
> 顶层固定四个编号目录：`src` / `installer` / `docs` / `release`。

当前版本 **v4.8.18**（`src\version.txt` 为唯一来源），安装器成品已重出包（`AsrSubs_v4.8.18_安装器.exe`）。

## 目录

| 目录 / 文件 | 内容 | 体积 |
|---|---|---|
| `src\` | `AsrSubs.lua`（单文件 6935 行）、全部 Python 引擎脚本、`tools\` 测试与工具、`version.txt`、`sync_version.py` / `sync_payload.py` | 0.81 MB / 47 文件 |
| `installer\` | `payload\`（打包载荷）、`AsrSubs.iss`、`installer.py`、`build.bat` / `build.ps1`（`build\ dist\` 由 build.bat 运行时自动重建，当前未生成） | 2.90 MB / 24 文件 |
| `docs\` | `开发文档.md`（架构 + 版本 + UI 重构 + 测试 + 工作流）、`使用说明.txt`（面向用户）、`UI设计预览.png`、`UI方案B对照草图.png`、`AI交棒文档.md`（偏旧）、`历史对比资料.md`、`版本差距盘查_v3.0.5_vs_v3.2.6.md`、`卸载修复说明.txt` | 0.39 MB / 8 文件 |
| `release\` | `AsrSubs_v4.8.18_安装器.exe`（12,456,165 字节，MD5 `35359ccf…`）+ `README_说明.txt`（出包/装包说明；v4.8.17 成品同目录保留备查） | 23.2 MB / 3 文件 |
| `D:\AsrSubs_整合_删除前备份_20261031\99_归档\`（**已移出本包**） | 历史快照：`03_部署副本` / `04_日志` / `05_旧开发分支zip` / `06_迁移后C盘残留` / `07_2.x备份` / `08_旧版本清理` / `10_脚本菜单清理` / `11_v4.0.9整理` / `12_v2.0.10旧备份归档` / `13_改名清洗脚本` | 77.73 MB |
| `README.md` | 项目概览（功能、目录、安装后布局、版本与同步流程） | 18 KB |
| `README_整合说明.md` | 本文件：目录职责、发布流程、验收状态、整合记录 | — |
| `NOTICE.md` | 致谢与技术来源说明 | 0.9 KB |
| `sync_dev.py` | 开发目录同步 / 巡检工具（`HERE` 自动取脚本所在目录） | 11.9 KB |

## 运行时位置（不在本目录，切勿混同）

```
D:\AsrSubs\engine\      ← Resolve 实际加载的脚本（AsrSubs.lua 等）
D:\AsrSubs\runtime\     ← Python 运行环境（venv，含 lupa / PyInstaller 6.22.3）
D:\AsrSubs\models\      ← ASR / 对齐模型
D:\AsrSubs\data\        ← 输出 SRT、日志、缓存（output / logs / cache）
C:\ProgramData\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility\AsrSubs\ ← 菜单入口
```

**四份 `AsrSubs.lua` 必须 MD5 一致**（当前 `b17e8253…`）：
`src` / `D:\AsrSubs\engine` / `installer\payload` / 菜单目录。
（2.x 的第 5 份 `engine\packer\payload` 已归档进 `删除前备份\99_归档\11_v4.0.9整理_20261031\`。）

## 发布流程（严格按序）

```bat
:: 1) 改完代码后，先同步到 engine（否则 --deploy 的回灌会覆盖你的改动）
copy src\*.lua  D:\AsrSubs\engine\
copy src\*.py   D:\AsrSubs\engine\

:: 2) 升版本
编辑 src\version.txt  →  python src\tools\sync_version.py

:: 3) 推 payload + 部署
python src\tools\sync_payload.py
python sync_dev.py --deploy

:: 4) 验收
python src\tools\verify_all.py            :: 期望 16/16
python src\tools\check_live_readonly.py   :: 真机只读巡检

:: 5) 出包（在 src 下）
::    installer\build.bat → dist\AsrSubs安装器.exe
::    改名带版本号后拷进 release\（细节见 release\README_说明.txt）
```

> `sync_dev.py` 的 `HERE` 自动取脚本所在目录：
> `PAYLOAD` → `installer\payload`，`DOC` → `docs`。
> 从本目录直接跑 `python sync_dev.py` 显示三项全"一致"。

## 上一轮整合记录（2026-10-31 收尾）

> 以下为上一轮整合当时的处理记录，所涉路径反映**当时**的目录状态（`99_归档\` 其后已移出本包，见下节）。

| 项目 | 处理 |
|---|---|
| `release\README_说明.txt` | **补缺**：原目录只有 exe、没有任何出包/装包说明；现补入（含当前 exe 大小/MD5、三步出包、Inno Setup 中文语言文件提示） |
| `README.md` | **刷新**：版本从 v4.0.9 → v4.8.14；§0 部署地图改为 4 份 + packer 已归档；`09_归档` → `删除前备份\99_归档`；目录树按整合包实际结构重写 |
| `README_整合说明.md`（本文件） | **纠正**：原文写 `01_文档\` / `02_构建\`，与实际 `docs\` / `installer\` 不符；`release` 也不再是空目录 |
| `docs\开发文档.md` | **纠正**：5 处 `09_归档` → `删除前备份\99_归档`；README 状态注记改为「已刷新到 v4.8.14」 |
| `src\__pycache__`、`installer\__pycache__` | **清理**：2 个目录内 8 个 `.pyc` + 5 个散落 `.pyc`（可再生成） |
| `删除前备份\99_归档\12_v2.0.10旧备份归档_20261031\`、`删除前备份\99_归档\13_改名清洗脚本_20261030\` | **留档**：从待删备份里取出仍有史料价值的文档；根目录散落的一次性改名脚本（`_scrub.py` / `_scrub2.py`）也收进来 |
| `..\AsrSubs_prechange.bak\`、`..\AsrSubs_旧_20261031\` | **删除**：与整合包重复的旧树（详见根目录 `_整合总览_20261031.md`） |

## 本轮整理记录（2026-10-31 晚 · 清理 + 重命名）

| 项目 | 处理 |
|---|---|
| `99_归档\` | **删除**：1181 个历史旧文件 / 80 MB。完整副本在 `D:\AsrSubs_整合_删除前备份_20261031\99_归档\` |
| `installer\build\`、`dist\` | **删除**：PyInstaller 中间产物与安装核心（1023 文件 / 51 MB）。`build.bat` 每次运行都会自行 `rmdir build` + `rmdir dist` 后重建，删掉不影响打包 |
| `src\__pycache__`、`installer\__pycache__` | **删除**：编译缓存（8 个 `.pyc`），随用随生成 |
| `release\` | **补齐**：此前目录内只有说明 txt、**缺 exe**（文档与事实不符）；已从 `dist\` 取当前 v4.8.15 成品按 README 约定命名存入，MD5 复核一致 |
| 四个顶层目录 | **重命名**：`00_源码` → `src`、`01_构建与安装器` → `installer`、`02_文档` → `docs`、`03_安装包` → `release`（编号从 1 起步，保持 源码→构建→文档→安装包 的工作流顺序） |
| 路径引用 | **同步更新**：22 个文件 / 193 处目录名引用（`sync_payload.py`、`sync_version.py`、`verify_all.py`、`sync_dev.py`、`build.bat`、`AsrSubs.iss` 及全部文档） |
| 归档类引用 | **改指实际位置**：`99_归档\…` → `D:\AsrSubs_整合_删除前备份_20261031\99_归档\…`（19 处），并把目录树 / 表格改为反映当前真实结构 |

> 净结果：136 MB / 2297 文件 → **16.0 MB / 85 文件**；开发与打包链路未受影响（见下方验收状态）。

## 本轮整合记录（2026-11-01 · 安装器修复 + 一键体验 + 文档重排）

| 项目 | 处理 |
|---|---|
| `installer\AsrSubs.iss` | **修复 P0 两处**：① 盘符校验 `GetDriveTypeA` → `GetDriveTypeW`（ANSI 版把 Unicode 字符串读错，对任何盘符都返回「找不到这个盘」，用户截图复现）；② `InitializeWizard` 不再展开 `{app}`（向导初始化前该常量不可用，静默安装直接退出码 1，用户截图复现「内部错误」），升级判断改走注册表卸载键 `{#MyAppIdGuid}_is1` |
| `installer\AsrSubs.iss` | **一键体验**：新增 `PickBestDrive()`——全新安装自动预填「空间最大的本地固定盘」（够 7 GB 者优先）；`DisableWelcomePage=yes` 跳过欢迎页；预填结果写 Log |
| `installer\installer.py` | `default_base()` 从「D 盘优先」改为枚举本地固定盘取空间最大者，与 .iss 预填逻辑统一 |
| `installer\build.bat` | 增加 tkinter 闸门：打包 Python 无 tkinter 时直接报错拦住（否则打出的安装核心启动即退） |
| `docs\使用说明.txt` | **重新排版**：七大分区 + 分隔线 + 术语对齐表 + 故障速查表，内容零增删；抬头版本行格式保留（sync_version 依赖） |
| 版本号 | v4.8.15 → v4.8.17（v4.8.16 为修复过程中的中间构建），六处同步 |
| `release\` | 重出包：`AsrSubs_v4.8.17_安装器.exe`（12,456,521 字节，MD5 `d923ab212e1a32ccbd3357025f4bee21`），`README_说明.txt` 重写 |
| 装机版两份 `AsrSubs.lua` | 停留在 v4.8.16（`71867272…`）——本版引擎改动只有版本号字符串，功能零差异；刷新方式见 `README.md` §0 |

## 本轮整合记录（2026-11-01 下午 · 模型下载「下不动」修复）

| 项目 | 处理 |
|---|---|
| `installer\installer.py` | **修复下载干等**：用户实测复现——模型权重早已下完，向导却在 5 个镜像站未收录的可选小文件（`tokenizer.json` 等）上对三个源各重试两遍、每个不可达源干等 60 秒，白等 20~40 分钟。改为：① 超时/连接失败（WinError 10060 等）的源进**会话级黑名单** `dead`，后续文件直接跳过；② 小文件单次超时 60→20 秒；③ 各源均拿不到的文件打一行「跳过」日志不再刷屏。404/403 不拉黑（源可达只是没这个文件） |
| 隔离测试 | 本地 HTTP 服务模拟三场景（正常 / 404 / 挂起 30 秒），10 项断言全过：404 不拉黑、挂起源一次拉黑、次文件 0.0 秒跳过（旧逻辑要再等 87 秒） |
| 版本号 | v4.8.17 → v4.8.18，六处同步；build.bat 全链路重打 |
| `release\` | 重出包：`AsrSubs_v4.8.18_安装器.exe`（12,456,165 字节，MD5 `35359ccfb16713f2087cae2baf6e9e3d`），v4.8.17 成品保留备查 |

## 验收状态（2026-11-01 · 安装器修复轮重跑）

| 项 | 结果 |
|---|---|
| 版本 | v4.8.18（version.txt / Lua / iss / installer.py / qwen_version / 使用说明 六处一致） |
| 离线验收 | **16/16 全通过**（`python tools\verify_all.py`，2026-10-31 整理后跑；本轮未改引擎逻辑，未重跑） |
| payload 一致 | 19 个文件逐字节一致（`sync_payload.py --check`，build.bat 三道闸通过） |
| 部署一致 | 装机版两份 `AsrSubs.lua` 互为一致但为 **v4.8.16**（`71867272…`），比仓库旧一个版本；本版引擎仅版本号字符串变化 |
| 安装器 | `release\AsrSubs_v4.8.18_安装器.exe`（12,456,165 字节），版本资源 4.8.18，MD5 `35359ccfb16713f2087cae2baf6e9e3d`（已复核） |
| 下载逻辑隔离测试 | 10/10 通过（正常下载 / 404 不拉黑 / 超时拉黑且有界 / 黑名单跳过零耗时，本地 HTTP 服务模拟） |
| 装机实测 | D:\AsrSubs 实装完成：两个模型权重 + 8 文件齐全、safetensors 头部校验合法（612/708 张量）、脚本部署 09:13 完成、向导进程正常退出 |
| 删除前备份 | `D:\AsrSubs_整合_删除前备份_20261031`（2213 文件 / 132 MB，删除前逐文件计数核对一致） |
| 安装器实测 | 静默安装退出码 0、自动预填空间最大盘（D:，99.7 GB）、文件/图标/卸载器齐全、`unins000.exe` 可运行；卸载器完整流程测试尚未通过（退出码 1，疑与沙箱未提权有关，待复查） |
