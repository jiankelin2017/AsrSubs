# 开发说明（Development）

面向要改代码 / 出包的人。**用户看 [`README.md`](README.md)，这里只讲工程链路。**

## 1. 三份代码，别搞混

AsrSubs 同一份源码在三个位置存在，各有用处，容易漂移：

| 位置 | 是什么 | 谁在用 |
|---|---|---|
| `src/` | **规范源码**，唯一权威 | 人改这里 |
| `installer/payload/` | 安装载荷，`src/` 的逐字节副本 | 打安装包时被 PyInstaller 打进安装核心 |
| `D:\AsrSubs\engine\` | 本机引擎目录（Lua 里 `ASCII_ROOT` 指向它） | **Resolve 运行时真正加载的代码** |

改完 `src/` 不等于 Resolve 就跑新代码 —— 必须同步到 `engine\`。这就是
[`tools/sync_dev.py`](tools/sync_dev.py) 存在的原因。

```bat
py -3.12 tools\sync_dev.py            :: 只读巡检：engine ↔ src 差异 + 版本 + payload MD5
py -3.12 tools\sync_dev.py --sync     :: 把 engine 里已测的代码回灌进 src
py -3.12 tools\sync_dev.py --deploy   :: 回灌后推到 payload / Resolve 菜单 / engine
```

> ⚠ 顺序陷阱：回灌会把 engine 里的旧版本号一起带回来，覆盖掉刚注入的新版本。
> `sync_dev.py` 已在回灌后自动重跑 `sync_version.py`，不要手工插队。

## 2. 首次克隆后必须先做的两件事

```bat
py -3.12 src\tools\sync_payload.py     :: 生成 installer\payload\（不入库，克隆后为空）
```

`payload\get-pip.py` 是安装器联网获取的引导脚本，同样不入库；本地构建前请自备，
或让安装器在构建机上下载一次。

## 3. 改完代码的固定动作

```bat
py -3.12 src\tools\build_lua.py               :: Lua 单文件体检（行数 / 结构 / 语法）
py -3.12 src\tools\sync_version.py            :: 把 version.txt 注入五处版本号
py -3.12 src\tools\sync_payload.py            :: src → payload 同步
py -3.12 src\tools\verify_all.py              :: 18 项全量验收
py -3.12 tools\check_docs.py --strict --gates  :: 文档巡检 + 三道闸门（提交前必绿）
```

版本号只有一个来源：`src/version.txt`。改它，然后跑 `sync_version.py`，
会同步到 `AsrSubs.lua` / `AsrSubs.iss` / `installer.py` / `qwen_version.py` / `docs/使用说明.txt`
五处，**不要手改任何一处**。

## 4. 出包

```bat
installer\build.bat
```

链路：三道闸门校验 → PyInstaller（`installer.py` → `dist\安装核心\`）→ Inno Setup（`AsrSubs.iss`）
→ `installer\dist\AsrSubs安装器.exe`。

前置：Python 3.12（**必须带 tkinter**，安装核心是 tkinter GUI）、Inno Setup 6。
逐版成品的大小与 MD5 记在 [`docs/reference/reference-release-notes.md`](docs/reference/reference-release-notes.md)。

## 5. 目录约定

- `src/tools/` —— 源码自带的构建闸门与测试套件，依赖 `src\` 相对位置，**不要挪出去**。
- `tools/` —— 仓库级维护脚本（文档巡检、引擎同步），路径按自身位置推导，可在任意目录调用。
- `docs/` —— 文档体系。`docs/INDEX.md` 是唯一总表，新增文档必须登记，否则 `check_docs.py` 报错。
- `installer/payload/`、`installer/*.spec`、`build/`、`dist/` —— 全部是构建产物，已被 `.gitignore` 排除。

## 6. 文档纪律

改代码就要连带改文档，联动矩阵见
[`docs/guides/guide-doc-maintenance.md`](docs/guides/guide-doc-maintenance.md)。
提交前 `check_docs.py --strict` 必须退出码 0；它查的是「文档状态与文件实存是否自洽」，
技术结论对不对仍需人工复核。

## 7. 完整流程

- 开发工作流与漂移防护：[`docs/guides/guide-dev-workflow.md`](docs/guides/guide-dev-workflow.md)
- 出包与发布（严格按序）：[`docs/guides/guide-release.md`](docs/guides/guide-release.md)
- 架构决策与红线：[`docs/adr/`](docs/adr/)
