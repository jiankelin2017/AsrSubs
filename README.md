# AsrSubs

**在 DaVinci Resolve 里离线生成字幕，并原地挂到当前时间线 —— 音频不出本机。**

基于 Qwen3-ASR-0.6B 与 Qwen3-ForcedAligner-0.6B（词级强制对齐），全程本机推理，
不开任何网络端口，不上传任何素材。

![AsrSubs 界面](docs/design/assets/ui-2.0.3.png)

当前版本：**2.0.5**

---

## 这是什么

AsrSubs 是一个 DaVinci Resolve 的 Fusion 脚本插件：选中时间线 → 点「开始生成」→
音频被抽取到本地 → 离线识别出带时间码的字幕 → 点「适配字幕」把字幕挂到**当前时间线**
的字幕轨上。原视频、原音频轨不动，绝不新建时间线。

程序形态是 **Fusion Lua 单文件界面 + 常驻 Python 子进程**，两者靠 `engine\rt\` 下的
文件通信，不监听端口。

## 主要能力

| 能力 | 说明 |
|---|---|
| 离线识别 | Qwen3-ASR 本机推理，音频不离开机器 |
| 词级对齐 | ForcedAligner 提供词级时间戳，字幕边界更贴口型 |
| 原地落轨 | 字幕直接铺在当前时间线的字幕轨，视频不动、不新建时间线 |
| 字幕编辑 | 表格内改字、查找替换、多选删除、最多 50 步撤销 |
| 视频粗剪 | 删掉字幕行 → 写回 → 按删除区间切掉对应画面 |
| 断点续跑 | 同一素材再次识别会复用上次分段，只补没跑完的 |
| 纠错 / 热词 | 自定义纠错词表；jieba 统计高频词并可点击定位 |

## 环境要求

- Windows 10 / 11（x64）
- DaVinci Resolve 21.1 及以上（依赖其脚本 API）
- Resolve 首选项 → 系统 → 常规 → **外部脚本使用** = 本地 或 网络
- 磁盘：安装后运行环境 + 模型约 3.4~6 GB；有 NVIDIA 显卡选 GPU 版再 +2.5 GB
- 运行期 Python 3.12 与模型由安装器自动部署，用户无需自备

## 安装（普通用户）

1. 到 [Releases](https://github.com/jiankelin2017/AsrSubs/releases) 下载最新的 `AsrSubs-Setup-<版本>.exe`（即安装器，本地构建产物名为 `AsrSubs安装器.exe`）；
2. 双击运行 → 选安装位置 → 下一步；
3. 安装器自动下载运行环境与模型（3.4~6 GB，取决于 CPU / GPU 版本）；
4. 装完自动拉起部署向导；完成后在 Resolve 里 `工作区 → 脚本 → AsrSubs → AsrSubs` 打开。

菜单里没有 AsrSubs 就退出 Resolve 重开。详细操作见 [`docs/使用说明.txt`](docs/使用说明.txt)。

## 从源码开始（开发者）

```
AsrSubs/
├── src/                    唯一源码（Lua 单文件 + Python 引擎）
│   ├── AsrSubs.lua         Fusion 界面，单文件制，唯一源码
│   ├── *.py                引擎：识别 / 落轨 / 粗剪 / 导出 / 诊断
│   ├── models.lua|txt      模型清单与默认选择
│   ├── paths.lua|json      运行期路径约定
│   ├── version.txt         版本号唯一来源
│   └── tools/              构建闸门与测试套件（46 个脚本）
├── installer/              安装器工程
│   ├── AsrSubs.iss         Inno Setup 脚本
│   ├── installer.py        安装核心（tkinter GUI，PyInstaller 打包）
│   ├── build.bat           一键出包（校验 → PyInstaller → Inno）
│   └── payload/            安装载荷（构建产物，不入库，见下）
├── docs/                   全部文档（INDEX.md 是唯一总表）
│   ├── INDEX.md            文档总表：逐篇标注路径 / 状态 / 适用版本
│   ├── CHANGELOG.md        逐版变更
│   ├── adr/                架构决策（红线、放弃 R3、版本规则）
│   ├── design/             架构 / 引擎 / 界面 / 时间线 / 安装器设计
│   ├── guides/             开发工作流、出包、安装、故障处置
│   ├── reference/          模块清单、Resolve API 事实、测试真值、已知坑
│   └── archive/            已归档件（仅供溯源）
└── tools/                  仓库维护脚本
    ├── check_docs.py       文档防腐化巡检（只读）
    └── sync_dev.py         开发目录 ↔ engine 漂移检查与回灌
```

### 三道构建闸门（提交前必跑）

```bat
py -3.12 src\tools\build_lua.py          :: Lua 单文件体检
py -3.12 src\tools\sync_version.py --check   :: 五处版本号一致
py -3.12 src\tools\sync_payload.py --check   :: payload 与源码逐字节一致
py -3.12 tools\check_docs.py --strict --gates  :: 文档巡检 + 上述三闸门
```

### 打安装包

```bat
py -3.12 src\tools\sync_payload.py    :: 首次克隆后必须先生成 payload
installer\build.bat                   :: 需要 Python 3.12（含 tkinter）+ Inno Setup 6
```

产物：`installer\dist\AsrSubs安装器.exe`。

> `installer\payload\` 与 `installer\安装核心.spec` 都是构建产物，已被 `.gitignore` 排除。
> 克隆后第一次构建前必须跑 `sync_payload.py` 生成 payload，否则 PyInstaller 会打进空载荷。
> `payload\get-pip.py` 是构建时联网获取的上游引导脚本，同样不入库。

更多细节见 [`docs/guides/guide-dev-workflow.md`](docs/guides/guide-dev-workflow.md) 与
[`docs/guides/guide-release.md`](docs/guides/guide-release.md)。

## 文档

文档以中文为主，唯一入口是 [`docs/INDEX.md`](docs/INDEX.md)：逐篇标注路径、状态与
「文件是否已存在」，请按总表找资料，不要凭旧文档名猜路径。

| 想知道 | 去哪 |
|---|---|
| 怎么用 | [`docs/使用说明.txt`](docs/使用说明.txt) |
| 每个版本改了什么 | [`docs/CHANGELOG.md`](docs/CHANGELOG.md) |
| 架构 / 引擎 / 界面 / 时间线设计 | `docs/design/` |
| 改代码、同步、防漂移 | [`docs/guides/guide-dev-workflow.md`](docs/guides/guide-dev-workflow.md) |
| 出包与发布 | [`docs/guides/guide-release.md`](docs/guides/guide-release.md) |
| 故障处置 | [`docs/guides/guide-troubleshoot.md`](docs/guides/guide-troubleshoot.md) |
| Resolve API 事实与已知坑 | `docs/reference/` |
| 架构红线与决策记录 | `docs/adr/` |

## 已知限制

- 仅 Windows；仅在 DaVinci Resolve 21.1 上验证过。
- 落轨后 Resolve 会合并过短 / 同帧 / 重叠的字幕条目，实际轨上条数可能少于 SRT 行数。
- 粗剪必须先「字幕更新」写回才能执行；切口前后各留 0.10 秒，间隔小于 0.30 秒的相邻段会合并。
- 1.7B 模型显存占用明显更高，需要更多显存。
- 完整清单见 [`docs/reference/reference-limitations.md`](docs/reference/reference-limitations.md)。

## 许可与致谢

- 本项目以 **GNU General Public License v2.0** 发布，全文见 [`LICENSE`](LICENSE)。
- 运行时依赖（CPython、PyTorch、transformers、Qwen3-ASR、ffmpeg）各自按其原许可证分发，
  本仓库不收录其源码或二进制，安装阶段由安装器联网下载。清单与下载来源见 [`NOTICE.md`](NOTICE.md)。

## 免责声明

本项目为个人开发的第三方脚本，与 Blackmagic Design 无任何隶属或背书关系。
DaVinci Resolve / Fusion 是 Blackmagic Design Pty. Ltd. 的商标。
使用前请自行备份工程与素材。
