--[[
    AsrSubs · Fusion UI 样式能力探针
    ============================================================
    目的：确认 StyleSheet（Qt QSS 子集）在当前 Resolve / Fusion 版本上
          到底哪些属性真正生效，为界面视觉升级定档。

    用法（二选一）：
      ① Resolve 内：工作区 → 脚本 → probe_ui_style
      ② 命令行：fuscript.exe -l probe_ui_style.lua

    判定：右侧控件变成指定的高饱和色 = 该属性生效；
          保持默认灰 / 默认外观 = 不生效。

    ★ 本文件只读：不修改任何产品代码、不碰工程、不写任何文件。
]]

-- ── 取 UIManager（Resolve 内与 fuscript 两种环境都试一遍）──────────
local resolve = nil
pcall(function() resolve = Resolve() end)
local fu = nil
if resolve then pcall(function() fu = resolve:Fusion() end) end
if not fu then pcall(function() fu = fusion end) end

local ui = nil
if fu then pcall(function() ui = fu.UIManager end) end
if not ui then
    print("[probe] 取不到 UIManager —— 请在 Resolve 内运行本脚本")
    return
end

local disp = bmd.UIDispatcher(ui)
if not disp then
    print("[probe] UIDispatcher 创建失败")
    return
end

-- ── 样式表：每组一个极端对比色，肉眼一眼可辨 ──────────────────────
--   刻意不写 QWidget{background} 通配，避免污染其它控件的判断。
local QSS = [[
    QWidget { font-size: 13px; }

    QPushButton#BtnBg {
        background-color: #C0392B;
        color: #FFFFFF;
        border: none;
        padding: 6px 12px;
    }

    QPushButton#BtnRound {
        border: 2px solid #2980B9;
        border-radius: 12px;
        background-color: #14384A;
        color: #FFFFFF;
        padding: 6px 12px;
    }

    QPushButton#BtnDis {
        background-color: #27AE60;
        color: #FFFFFF;
        border: none;
        padding: 6px 12px;
    }
    QPushButton#BtnDis:disabled {
        background-color: #27AE60;
        color: #FFFFFF;
    }

    QLabel#LblColor { color: #E67E22; font-size: 15px; }

    QLabel#Pill {
        background-color: #8E44AD;
        color: #FFFFFF;
        border-radius: 11px;
        padding: 4px 14px;
    }

    QLineEdit#EditPad {
        border: 2px solid #16A085;
        background-color: #102A28;
        color: #FFFFFF;
        padding: 14px 18px;
    }

    QTreeView#TreeAlt {
        background-color: #141414;
        alternate-background-color: #5D4037;
        color: #E0E0E0;
    }
    QHeaderView::section {
        background-color: #4A148C;
        color: #FFFFFF;
        padding: 5px;
        border: none;
    }

    QWidget#BoxTint { background-color: #145A32; }
]]

local win = disp:AddWindow({
    ID = "StyleProbeWin",
    WindowTitle = "AsrSubs 样式能力探针",
    Geometry = { 80, 80, 800, 660 },
    Spacing = 6,
    StyleSheet = QSS,
}, ui:VGroup{ ID = "Root", Spacing = 6,
    ui:Label{ ID = "Title", Weight = 0,
              Text = "Fusion UI 样式能力探针 —— 逐行看右侧控件是否变色" },
    ui:Label{ ID = "Hint", Weight = 0,
              Text = "右侧变成高饱和色 = 生效；保持默认灰 = 不生效。共 8 项。" },

    ui:HGroup{ ID = "Row1", Weight = 0, Spacing = 8,
        ui:Label{ ID = "D1", Weight = 0.55,
                  Text = "1) 按钮底色 background-color → 右侧应变红" },
        ui:Button{ ID = "BtnBg", Weight = 0.45, Text = "按钮底色测试" },
    },

    ui:HGroup{ ID = "Row2", Weight = 0, Spacing = 8,
        ui:Label{ ID = "D2", Weight = 0.55,
                  Text = "2) 边框 + 圆角 border / border-radius → 应见蓝色圆角框" },
        ui:Button{ ID = "BtnRound", Weight = 0.45, Text = "圆角边框测试" },
    },

    ui:HGroup{ ID = "Row3", Weight = 0, Spacing = 8,
        ui:Label{ ID = "D3", Weight = 0.55,
                  Text = "3) 禁用态 :disabled → 本按钮已禁用，应仍为绿色" },
        ui:Button{ ID = "BtnDis", Weight = 0.45, Enabled = false,
                   Text = "禁用态测试" },
    },

    ui:HGroup{ ID = "Row4", Weight = 0, Spacing = 8,
        ui:Label{ ID = "D4", Weight = 0.55,
                  Text = "4) 标签文字色 QLabel color → 右侧应变橙" },
        ui:Label{ ID = "LblColor", Weight = 0.45, Text = "标签文字色测试" },
    },

    ui:HGroup{ ID = "Row5", Weight = 0, Spacing = 8,
        ui:Label{ ID = "D5", Weight = 0.55,
                  Text = "5) 标签圆角背景（胶囊）→ 应见紫色圆角块" },
        ui:HGroup{ ID = "PillWrap", Weight = 0.45,
            ui:Label{ ID = "Pill", Weight = 0, Text = "紫色胶囊" } },
    },

    ui:HGroup{ ID = "Row6", Weight = 0, Spacing = 8,
        ui:Label{ ID = "D6", Weight = 0.55,
                  Text = "6) 输入框内边距 padding → 右侧输入框应明显变高" },
        ui:LineEdit{ ID = "EditPad", Weight = 0.45, Text = "内边距测试" },
    },

    ui:Label{ ID = "D7", Weight = 0,
              Text = "7) 树交替行色 + 表头色 → 第 2 行应偏棕、表头应偏紫" },
    ui:Tree{ ID = "TreeAlt", ColumnCount = 3, AlternatingRowColors = true,
             Weight = 1 },

    ui:HGroup{ ID = "Row8", Weight = 0, Spacing = 8,
        ui:Label{ ID = "D8", Weight = 0.55,
                  Text = "8) 分组容器底色 QWidget → 整行应出现绿色背景块" },
        ui:HGroup{ ID = "BoxTint", Weight = 0.45,
            ui:Label{ ID = "TintLbl", Weight = 1, Text = "容器底色测试" } },
    },

    ui:HGroup{ ID = "RowClose", Weight = 0, Spacing = 8,
        ui:Label{ ID = "Foot", Weight = 1,
                  Text = "看完把没变色的编号告诉我即可，例如「3、5、8 没变色」" },
        ui:Button{ ID = "CloseBtn", Weight = 0, Text = "关闭" },
    },
})

if not win then
    print("[probe] AddWindow 返回空 —— 该环境不支持 UIDispatcher 窗口")
    return
end

-- ── 填充树：3 行足够看出交替色 ────────────────────────────────────
pcall(function()
    local items = win:GetItems()
    local tree = items and items.TreeAlt
    if not tree then return end
    for i = 1, 4 do
        local it = tree:NewItem()
        it.Text[1] = "第 " .. i .. " 行"
        it.Text[2] = "交替行色"
        it.Text[3] = "看底色是否不同"
        tree:AddTopLevelItem(it)
    end
    tree:SetColumnWidth(0, 120)
    tree:SetColumnWidth(1, 180)
end)

-- ── 关闭：两种方式都绑，任一生效即可 ──────────────────────────────
pcall(function()
    win.On["StyleProbeWin"].Close = function()
        pcall(function() win:Hide() end)
        pcall(function() disp:ExitLoop() end)
    end
end)
pcall(function()
    win.On.CloseBtn.Clicked = function()
        pcall(function() win:Hide() end)
        pcall(function() disp:ExitLoop() end)
    end
end)

pcall(function() win:Show() end)
pcall(function() disp:RunLoop() end)
pcall(function() win:Hide() end)
print("[probe] 结束")
