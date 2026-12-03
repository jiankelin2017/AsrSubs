# -*- coding: utf-8 -*-
"""UI 构建冒烟测试（2.0.5 / 第三批新增）

目标：**真的执行 App:BuildUI**，而不是只编译。它要能挡住这类回归：
    · 布局表写错（少逗号、控件没落进窗口）→ 构建直接抛错
    · 控件 ID 被改名/删掉 → 事件绑定静默失效（Fusion 的 pcall 会吞）
    · 初始化状态不对（脏徽标该藏没藏、进度条该空没空）
    · 左栏折叠、删行即剪确认这类"只有点一下才知道"的逻辑

做法：用假 ui / 假 dispatcher / 假控件表（记录属性），不连 DaVinci。
    · 元素构造器原样返回传入的表，并按 ID 收集成 items
    · win.On 是自动生长的表（照着 Fusion 的用法赋值就能绑上）
    · MessageBox 返回 nil —— 顺便验证"返回值无法判定"时不会静默执行
    · WorkerAlive 打桩为 true，避免真的去拉起 python 子进程
    · io.open 对 AsrSubs_error.log 打桩，避免往安装目录写测试日志
"""
import io
import re
import sys

import lupa

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUA = os.path.join(ROOT, "AsrSubs.lua")

# ── 主窗口里必须存在的控件（改布局时这张表就是契约）─────────────────
MAIN_IDS = [
    "VerBtn", "SubTrackInfo", "ParamBtn",
    "StartBtn", "StopBtn", "LandBtn", "CutBtn", "TxtBtn",
    "ProgBar", "NextHint", "LeftToggleBtn",
    "LeftMid", "RightMid", "CorrEdit", "HotTree",
    "LoadPoolBtn", "LoadTrackBtn", "FindInput", "FindNextBtn",
    "ReplaceInput", "ReplaceOneBtn", "ReplaceAllBtn",
    "SelectAllChk", "InvertBtn", "HitLbl", "SelCountLbl", "DelSelBtn",
    "SubTree", "SubEdit", "AutoCutChk", "DirtyLbl", "UndoBtn",
    "UpdateSubsBtn", "RowInfoLbl", "Status", "StatusTC",
]

# 必须绑上 Clicked 的按钮
CLICK_BTNS = [
    "StartBtn", "StopBtn", "LandBtn", "CutBtn", "TxtBtn",
    "FindNextBtn", "ReplaceOneBtn", "ReplaceAllBtn",
    "SelectAllChk", "InvertBtn", "DelSelBtn", "UndoBtn",
    "LoadPoolBtn", "LoadTrackBtn", "ParamBtn", "VerBtn",
    "UpdateSubsBtn", "LeftToggleBtn",
]

FAKE_UI = r'''
local M = {}

-- 自动生长的 On 表：win.On.StartBtn.Clicked = f 这种写法要能挂上
local function new_on()
  local t = setmetatable({}, {__index = function(tt, k)
      local v = setmetatable({}, {__index = function(vv, kk)
          local w = {}
          rawset(vv, kk, w)
          return w
      end})
      rawset(tt, k, v)
      return v
  end})
  return t
end

local METHODS = {
  SetHeaderLabels = true, Clear = true, AddItems = true, AddItem = true,
  SetCurrentIndex = true, SetCurrentItem = true, ScrollToItem = true,
  IndexOfTopLevelItem = true, TopLevelItem = true, TakeTopLevelItem = true,
  CurrentItem = true, SelectedItems = true, NewItem = true,
  AddTopLevelItem = true,
}

local function ctl()
  return setmetatable({}, {__index = function(t, k)
      if METHODS[k] then
          local f = function() return nil end
          rawset(t, k, f)
          return f
      end
      return nil
  end})
end

local function collect(node, out)
  if type(node) ~= "table" then return end
  if node.ID ~= nil then out[node.ID] = ctl() end
  for _, v in pairs(node) do
    if type(v) == "table" and v ~= node then collect(v, out) end
  end
end

function M.make()
  local ui = {}
  local function el(self, t) return t or {} end
  for _, n in ipairs({"Label", "Button", "TextEdit", "LineEdit", "ComboBox",
                      "CheckBox", "Tree", "HGroup", "VGroup"}) do
    ui[n] = el
  end
  ui.VGap = function(self, n) return {VGap = n} end
  ui.Font = function(self, t) return t or {} end
  -- MessageBox 返回 nil：模拟"有这个 API 但给不出答复"
  ui.MessageBox = function(self) return nil end
  ui.Timer = function(self, t)
    return {ID = t and t.ID, Start = function() end, Stop = function() end}
  end

  local disp = {}
  disp.On = new_on()
  disp.ExitLoop = function() end
  disp.RunLoop = function() end
  disp.AddWindow = function(self, props, root)
    local items = {}
    collect(root, items)
    local w = {
      ID = props and props.ID,
      On = new_on(),
      Visible = false,
      Geometry = props and props.Geometry,
    }
    function w:GetItems() return items end
    function w:Show() self.Visible = true end
    function w:Hide() self.Visible = false end
    w.items = items
    return w
  end
  return ui, disp
end

return M
'''


def load_app(rt):
    src = io.open(LUA, encoding="utf-8").read()
    src = re.sub(r'if resolve == nil and type\(Resolve\) == "function" then'
                 r'[\s\S]*$', "", src)
    src += "\nreturn App\n"
    return rt.execute(src)


def main():
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    # 别把测试日志写进安装目录
    rt.execute(r'''
do
  local real_open = io.open
  io.open = function(p, m)
    if type(p) == "string" and p:find("AsrSubs_error.log", 1, true) then
      return {write = function() end, close = function() end,
              seek = function() return 0 end, read = function() return "" end}
    end
    return real_open(p, m)
  end
end
''')
    App = load_app(rt)
    fake = rt.execute(FAKE_UI)
    ui, disp = fake.make()

    # 打桩：不真的去拉 python；时间线信息读不到也不影响构建
    App.WorkerAlive = rt.eval("function(self) return true end")

    fails = []

    def check(label, cond, extra=""):
        if not cond:
            fails.append(label + (("：" + extra) if extra else ""))

    # ① 构建本身不能抛错
    try:
        App.BuildUI(App, ui, disp)
    except Exception as e:
        print("!!! BuildUI 抛错：%s" % (str(e).strip(),))
        return 1

    win = App.S["win"]
    check("BuildUI 之后 App.S.win 应存在", win is not None)
    if win is None:
        print("!!! 没有窗口，后面无法继续")
        return 1
    items = win.GetItems(win)

    # ② 控件齐全
    missing = [i for i in MAIN_IDS if items[i] is None]
    check("主窗口控件缺失", not missing, ", ".join(missing))

    # ③ 事件都绑上了（Fusion 里绑不上不报错，只会"点了没反应"）
    unbound = []
    for bid in CLICK_BTNS:
        try:
            fn = win.On[bid]["Clicked"]
        except Exception:
            fn = None
        if not callable(fn):
            unbound.append(bid)
    check("按钮 Clicked 未绑定", not unbound, ", ".join(unbound))

    # ④ 初始状态
    check("脏徽标初始应隐藏", items["DirtyLbl"]["Visible"] is False)
    check("进度条初始应为空白占位", str(items["ProgBar"]["Text"]) == " ")
    check("左栏默认展开", items["LeftMid"]["Visible"] in (None, True))
    check("查找只有下一处（不放上一处）",
          items["FindPrevBtn"] is None, "不该存在 FindPrevBtn")

    # ⑤ 左栏折叠能切换
    try:
        win.On["LeftToggleBtn"]["Clicked"]()
    except Exception as e:
        check("左栏折叠回调抛错", False, str(e).strip())
    check("收起后 LeftMid 应隐藏", items["LeftMid"]["Visible"] is False)
    check("收起后右栏权重应为 1",
          abs(float(items["RightMid"]["Weight"]) - 1.0) < 1e-6,
          str(items["RightMid"]["Weight"]))
    try:
        win.On["LeftToggleBtn"]["Clicked"]()
    except Exception:
        pass
    check("展开后 LeftMid 应恢复显示", items["LeftMid"]["Visible"] is True)

    # ⑥ 删行即剪：确认框不可用（返回 nil）→ 直接开启，不再要求点第二次
    items["AutoCutChk"]["Checked"] = True
    App.S["autoCut"] = False
    try:
        win.On["AutoCutChk"]["Clicked"]()
    except Exception as e:
        check("删行即剪回调抛错", False, str(e).strip())
    check("确认框不可用时应直接开启", App.S["autoCut"] is True)
    check("勾选应保持", items["AutoCutChk"]["Checked"] is True)

    # ⑦ 设置弹窗也能建起来（懒创建，最容易出问题的一条）
    try:
        wset = App.EnsureSettings()
    except Exception as e:
        wset = None
        check("设置弹窗抛错", False, str(e).strip())
    check("设置弹窗应创建成功", wset is not None)
    if wset is not None:
        sit = wset.GetItems(wset)
        for cid in ("LangCombo", "ModelCombo", "MaxEdit", "AllPunct",
                    "NoPunct", "SplitPause", "SidecarChk", "LogEdit",
                    "SetTrackInfo", "SetCloseBtn"):
            check("设置弹窗缺控件 " + cid, sit[cid] is not None)

    if fails:
        print("!!! UI 构建冒烟 %d 处不符合预期 !!!" % len(fails))
        for f in fails:
            print("  - " + f)
        return 1

    print("PASS UI 构建：主窗口 %d 个控件齐全、%d 个按钮全部绑定"
          % (len(MAIN_IDS), len(CLICK_BTNS)))
    print("PASS 初始态：脏徽标隐藏 / 进度条空白 / 无「上一处」/ 左栏默认展开")
    print("PASS 交互：左栏折叠往返、删行即剪直接开启（无二次确认）、设置弹窗懒创建")
    return 0


if __name__ == "__main__":
    sys.exit(main())
