---
title: 参考 · Fusion UI 样式能力实测
type: reference
status: Active
version: 1.0.0
last_update: 2026-12-03
applies_to: AsrSubs 2.0.1
maintainer: Jian
supersedes: —
superseded_by: —
---

# 参考 · Fusion UI 样式能力实测

## 一句话摘要

Fusion 的 `UIManager` 只认**控件级** `StyleSheet`，窗口级 `#ID` 选择器一律失效；禁用态不会自动变灰，必须手动换样式；控件是包装类，`objectName` 读不到也写不进。

## 当前有效结论

| 结论 | 实测依据 |
|---|---|
| **窗口级 `StyleSheet` 里的 `#ID` 选择器全部失效** | 三轮探针，`AddWindow{ StyleSheet = "#StartBtn{background:#f00}" }` 后取色仍是系统默认色 |
| **控件级 `o.StyleSheet = "..."` 生效** | `Button` / `Label` / `LineEdit` / `Tree` / `HGroup` 均实测变色 |
| 控件级支持：`background-color`、`color`、`border`、`border-radius`、`padding` | 逐项单独探针，像素取色与预期色差 ≤ 2 |
| **`:disabled` 伪状态失效** | 同一个 `StyleSheet` 同时写正常态与 `:disabled`，禁用后颜色不变（仍是正常态那份） |
| **禁用不会自动变灰** | `o.Enabled = false` 后控件外观无任何变化，必须显式换 `StyleSheet` |
| `QHeaderView::section` 在**窗口级**有效 | 表头底色 / 文字色 / padding 都按预期生效（唯一生效的窗口级规则） |
| `QWidget { font-size: 13px }` 在窗口级有效 | 全局字号确实变大（继承类选择器可用，`#ID` 不可用） |
| `HGroup` 容器的 `StyleSheet` 生效 | 可给容器铺底色做「卡片」 |
| **不能设 `min-height`** | 写了不报错也不生效；控件高度只能靠 `Weight` 与内容撑 |
| **控件只能在 `AddWindow` 时定义** | 运行时无法动态增删控件；第二个窗口只能在点击事件里 `AddWindow`，启动阶段第二次 `AddWindow` 静默返回 `nil` |
| `ui:Label` 宽度**按创建时文本算死** | 后续改 `Text` 不会自动加宽，初始文本必须写足 |
| 控件是**包装类**，`ClassName` = `UIButton` / `UILabel` / `UIVGroup` | `o.objectName` 恒为 `nil`，赋值也不回读；`ID` 只是 `GetItems()` 的字典键，不是 Qt objectName |
| `Tree:SetHeaderLabels({...})` 有效 | 表头文字可改；不设则显示 Qt 默认列号 1/2/3 |
| `Tree.HeaderHidden = true` 有效 | 单列列表可藏掉无意义的列头 |
| `Tree.AlternatingRowColors` 有效 | 交替行底色正常 |
| `Tree:NewItem()` + `AddTopLevelItem` 有效 | 可逐行填数据；`Clear()` 与 `TakeTopLevelItem(0)` 双保险清空 |

## 关键变更

| 版本 | 变更 | 原因 |
|---|---|---|
| 2.0.0 | 删掉 1.2.5 那 90 行窗口级 `#ID` QSS，压成 2 条 | 那 90 行**从来没生效过**，只是让人以为「样式改不动是 Fusion 的限制」 |
| 2.0.0 | 新增 `App:BtnSet(id, styleKey, enabled)` 统一入口 | 全项目十几处在改 `Enabled`，散着写必然漏配色 |
| 2.0.1 | 开窗补一次 `EnableButtons()` | 1.2.5 起开窗从不调它，空时间线上「停止 / 适配字幕 / 导出TXT / 视频粗剪」看着能点、实际 `Enabled=false` |

## 操作 / 参考细节

### 探针方法（可复现）

`fuscript.exe` 独立运行取不到 `UIManager`（它只在 Resolve 进程内可用），所以探针必须放进
`ProgramData\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility\` 下从菜单运行。
判定不能靠肉眼：用 PIL 抓屏，按预期 RGB 做容差比对（`TOL=12`、命中像素 `MIN_PIXELS=60`），
避免「看着像红色」这种主观结论。

### 唯一有效的窗口级写法

```lua
dispatcher:AddWindow{
    ID = "AsrSubs",
    StyleSheet = [[
        QWidget { font-size: 13px; }
        QHeaderView::section {
            background-color: #2F2F2F;
            color: #C8C8C8;
            padding: 5px;
            border: none;
        }
    ]],
}
```

其余一切配色都走控件级 `StyleSheet`。

### 配色必须与可用态同源

禁用态失效这一条决定了架构：**任何 `Enabled` 变更都必须伴随 `StyleSheet` 变更**。
2.0.x 把它收进单一入口，避免「改了 Enabled 忘了换色」：

```lua
function App:BtnSet(id, styleKey, enabled)
    local o = App.S.items[id]
    if not o then return end
    local on
    if enabled ~= nil then
        on = enabled and true or false
        pcall(function() o.Enabled = on end)
    else
        pcall(function() on = (o.Enabled == true) end)   -- 只回读刷新配色
    end
    pcall(function()
        o.StyleSheet = on and (STYLE[styleKey] or STYLE.normal) or STYLE.disabled
    end)
end
```

调用约定：

- 要改状态 → 传第三个参数，一次写 `Enabled` + 配色。
- 只想按当前状态重刷配色 → 第三参传 `nil`。
- **不要**再出现「直接写 `o.StyleSheet = ...`」的地方，否则会和 `Enabled` 分家。

### 副作用提醒

`Enabled = false` 的控件不会出现在 Windows UIA 树里。这可以用来反向验证：
如果某个按钮在 UI 树里查不到，说明它确实是禁用态 —— 2.0.1 修之前
「停止 / 适配字幕 / 导出TXT / 视频粗剪」就是「UI 树里没有 + 屏幕上看不出差别」，
两个信号互相矛盾，才暴露出这个缺陷。

## 失效内容说明

本文所有结论基于 **DaVinci Resolve Studio 21（Windows）** 实测。
换 Resolve 大版本后应重跑探针再采信：Fusion 的 UI 层是 Qt 包装，
官方从未把它列为受支持 API，行为可能随版本变化。
