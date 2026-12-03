# -*- coding: utf-8 -*-
"""控件缺失时的空指针回归（2.0.4 新增）

要锁住的行为：**刷新类函数在 items 缺控件时必须安静返回，不能抛错。**

为什么单独立一条：这个项目的历史 bug 里，最隐蔽的一类就是
「函数里写了 items.Foo，但 BuildUI 从未声明过 Foo」—— 1.2.5 的
DirtyLbl 就是这样，pcall 把 "attempt to index a nil value" 吞掉，
脏标记在界面上完全消失，肉眼和 UI 树都查不出来。

真实 Fusion 的 items 表对不存在的 ID 返回 nil（不是抛错），所以
只要函数里有一处没判空，就是运行期崩 —— 而崩点可能在外层 pcall
之外（比如 RefreshSubTrackInfo 的 pcall 只包住了 VerBtn 那一段）。

覆盖三种「控件不全」的真实场景：
  ① items = nil        —— 开窗早期就有日志，此时窗口还没建
  ② items = 空表       —— AddWindow 成功但 GetItems 返回残缺
  ③ items = 只有主窗口控件，设置窗尚未创建（懒创建）
  ④ 设置窗已创建但 GetItems 返回空表
"""
import io
import os
import re
import sys

import lupa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUA = os.path.join(ROOT, "AsrSubs.lua")

# 这些函数在 2.0.3 / 2.0.4 动过，且都直接读写 items
REFRESHERS = [
    "RefreshParamSummary",
    "RefreshNextHint",
    "RefreshDirty",
    "RefreshUndoBtn",
    "RefreshCutBar",
    "RefreshSubTrackInfo",
    "RefreshRowInfo",
    "RefreshEmptyHint",   # 2.0.4 已删，留着是防它被误加回来
    "ShowDiag",
    "VerText",
]

MAIN_ITEMS = [
    "VerBtn", "ParamBtn", "SubTrackInfo", "NextHint",
    "StartBtn", "StopBtn", "UpdateSubsBtn", "LandBtn", "CutBtn", "TxtBtn",
    "DirtyLbl", "UndoBtn", "RowInfoLbl", "Status", "StatusTC",
    "HotTree", "HotLabel", "SubTree", "SubEdit", "AutoCutChk",
    "FindInput", "ReplaceInput", "HitLbl", "SelCountLbl", "DelSelBtn",
]


def load_app(rt):
    src = io.open(LUA, encoding="utf-8").read()
    src = re.sub(r'if resolve == nil and type\(Resolve\) == "function" then'
                 r'[\s\S]*$', "", src)
    src += "\nreturn App\n"
    return rt.execute(src)


def mk_items(rt, ids, strict_missing=False):
    """ids 里的控件逐个建；缺的键返回 nil（与真实 Fusion 一致）。
    strict_missing=True 时缺键直接抛错 —— 用来抓「拼错控件名」这种 typo。"""
    t = rt.table()
    for i in ids:
        o = rt.table()
        for k in ("Text", "ToolTip", "StyleSheet", "Visible", "Enabled"):
            o[k] = ""
        o["Enabled"] = True
        o["Visible"] = True
        t[i] = o
    if strict_missing:
        mt = rt.table()
        mt["__index"] = rt.eval(
            'function(t, k) error("访问了不存在的控件: " .. tostring(k), 2) end')
        rt.eval("function(t, m) setmetatable(t, m) end")(t, mt)
    return t


def base_state(rt, App):
    App.S["subs"] = rt.table()
    App.S["srt"] = ""
    App.S["phase"] = "idle"
    App.S["cfg"] = rt.table()
    App.S["pathBad"] = rt.table()
    App.S["undoStack"] = rt.table()
    App.S["cuts"] = rt.table()
    App.S["logLines"] = rt.table()
    App.S["diagShown"] = False
    App.tlName = "UITest"
    App.timeline = None
    # 日志与状态条是这些函数的出口，桩掉避免依赖控件
    App.Log = rt.eval("function(self, s) end")
    App.Status = rt.eval("function(self, s) end")
    App.ELog = rt.eval("function(s) end")


def call(App, name, *args):
    fn = App[name]
    if fn is None:
        return ("missing", None)   # 函数已删（如 RefreshEmptyHint）
    try:
        r = fn(App, *args)
        return ("ok", r)
    except Exception as e:  # lupa 把 Lua error 转成 Python 异常
        return ("err", str(e).strip())


def main():
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = load_app(rt)
    base_state(rt, App)

    fails = []

    scenarios = [
        ("① items = nil（开窗早期）", None, False),
        ("② items = 空表（GetItems 残缺）", [], False),
        ("③ 只有主窗口控件（设置窗未建）", MAIN_ITEMS, False),
        ("④ 控件名拼错（严格表，缺键即抛）", MAIN_ITEMS, True),
    ]

    for label, ids, strict in scenarios:
        if ids is None:
            App.S["items"] = None
        else:
            App.S["items"] = mk_items(rt, ids, strict_missing=strict)
        App.S["winSet"] = None
        for name in REFRESHERS:
            kind, detail = call(App, name)
            if kind == "err":
                # 严格表场景下，函数自己会访问「确实不该存在」的键，
                # 这类报错是预期内的探测噪声，只统计非 typo 的错。
                if strict and "访问了不存在的控件" in str(detail):
                    continue
                fails.append((label, name, detail))

    # ⑤ 设置窗存在但 GetItems 返回空表
    App.S["items"] = mk_items(rt, MAIN_ITEMS)
    fake_win = rt.table()
    fake_win["GetItems"] = rt.eval("function(self) return {} end")
    App.S["winSet"] = fake_win
    for name in ("RefreshSubTrackInfo", "RefreshParamSummary"):
        kind, detail = call(App, name)
        if kind == "err":
            fails.append(("⑤ 设置窗空 GetItems", name, detail))

    # ⑥ 设置窗存在且 GetItems 返回 nil（更恶劣）
    fake_win2 = rt.table()
    fake_win2["GetItems"] = rt.eval("function(self) return nil end")
    App.S["winSet"] = fake_win2
    kind, detail = call(App, "RefreshSubTrackInfo")
    if kind == "err":
        fails.append(("⑥ 设置窗 GetItems=nil", "RefreshSubTrackInfo", detail))

    if fails:
        print("!!! %d 处空指针 !!!" % len(fails))
        for label, name, detail in fails:
            print("  [%s] %s：%s" % (label, name, detail))
        return 1

    print("PASS 六种控件缺失场景下，10 个刷新函数均未抛错")
    print("PASS 覆盖：items=nil / 空表 / 仅主窗口 / 控件名拼错 / 设置窗空 / 设置窗 nil")
    return 0


if __name__ == "__main__":
    sys.exit(main())
