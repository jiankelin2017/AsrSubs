# -*- coding: utf-8 -*-
"""忙时/闲时按钮组（2.0.2 回归）

要锁住的行为：
    ① 任务跑起来时「停止」必须是【可点 + 正常态配色】。
       改前 App:Start 里写的是 StopBtn.Enabled = true，但没换 StyleSheet ——
       禁用样式还留在控件上，于是停止按钮能点、看着却是灰的，
       用户以为停不了只能干等（2.0.1 真机才发现）。
    ② 闲下来时「停止」必须变回灰的，且配色一起变。
    ③ 闲时「开始生成」不能因为 SetBusyUI 就无条件点亮 ——
       必须仍然走 CanStart（没时间线 / 没片段要灰着）。
    ④ 「撤销」没有可撤的东西时应该是灰的（原来一直亮着，点了才说没有）。

判据：直接读回控件的 Enabled + StyleSheet，比 StyleSheet 里的色值。
不连 DaVinci：lupa 载入 AsrSubs.lua（摘掉入口块），控件用记账假对象。
"""
import io
import os
import re
import sys

import lupa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUA = os.path.join(ROOT, "AsrSubs.lua")

# STYLE 表里的关键色（见 AsrSubs.lua 顶部）
C_DISABLED = "2E2E2E"   # disabled 底色
C_NORMAL = "3A3A3A"     # normal 底色
C_PRIMARY = "185FA5"    # primary 底色

BTNS = ["StartBtn", "StopBtn", "LandBtn", "TxtBtn",
        "UpdateSubsBtn", "CutBtn", "UndoBtn"]


def load_app(rt=None):
    """★ 必须复用同一个 LuaRuntime：lupa 不允许把 A 运行时的表塞进 B 运行时
    （"cannot mix objects from different Lua runtimes"）。"""
    src = io.open(LUA, encoding="utf-8").read()
    src = re.sub(r'if resolve == nil and type\(Resolve\) == "function" then'
                 r'[\s\S]*$', "", src)
    src += "\nreturn App\n"
    if rt is None:
        rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    return rt, rt.execute(src)


def make_items(rt):
    """假控件：只带 BtnSet 会读写的三个字段。"""
    t = rt.table()
    for bid in BTNS:
        o = rt.table()
        o["Enabled"] = True
        o["StyleSheet"] = ""
        o["Text"] = ""
        o["ToolTip"] = ""
        t[bid] = o
    return t


class FakeTimeline:
    """一条视频轨、上面 1 个片段。items 必须是真 Lua 表（见 test_can_start）。"""

    def __init__(self, rt, n_items=1):
        self.rt = rt
        self.n = n_items

    def GetName(self):
        return "UITest"

    def GetTrackCount(self, kind):
        return 1 if kind in ("audio", "video") else 0

    def GetItemListInTrack(self, kind, idx):
        t = self.rt.table()
        for i in range(1, self.n + 1):
            t[i] = self.rt.table()
        return t


def fresh(rt, subs=0, srt="/tmp/a.srt", phase="idle", with_timeline=True):
    App = load_app(rt)[1]
    App.S["items"] = make_items(rt)
    t = rt.table()
    for i in range(1, subs + 1):
        r = rt.table()
        r["s"] = "00:00:01,000"
        r["e"] = "00:00:02,000"
        r["t"] = "第%d行" % i
        t[i] = r
    App.S["subs"] = t
    App.S["srt"] = srt if subs else ""
    App.S["phase"] = phase
    App.S["pathBad"] = rt.table()
    App.S["undoStack"] = rt.table()
    App.S["lastCut"] = ""
    App.S["cutSrt"] = ""
    App.S["cuts"] = rt.table()
    App.timeline = FakeTimeline(rt) if with_timeline else None
    return App


def btn(App, bid):
    o = App.S["items"][bid]
    return o["Enabled"], o["StyleSheet"]


def case_busy_lights_stop():
    """★ 核心回归：忙时「停止」可点且是正常态配色（不是灰的）。"""
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = fresh(rt, subs=0)
    App.SetBusyUI(App, True)

    en, ss = btn(App, "StopBtn")
    assert en is True, "忙时「停止」没变成可点"
    assert C_NORMAL in ss, "忙时「停止」没换成正常态配色，仍是：%s" % ss
    assert C_DISABLED not in ss, "忙时「停止」还带着禁用灰：%s" % ss

    en, ss = btn(App, "StartBtn")
    assert en is False, "忙时「开始生成」没锁死"
    assert C_DISABLED in ss, "忙时「开始生成」没变灰"
    print("PASS 忙时：停止可点+正常态 / 开始锁死+灰")


def case_idle_greys_stop():
    """闲下来「停止」必须变回灰的，且配色一起变。"""
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = fresh(rt, subs=0)
    App.SetBusyUI(App, True)
    App.SetBusyUI(App, False)

    en, ss = btn(App, "StopBtn")
    assert en is False, "闲时「停止」还是可点"
    assert C_DISABLED in ss, "闲时「停止」没变灰：%s" % ss
    print("PASS 闲时：停止变灰（配色同步）")


def case_idle_start_still_gated():
    """★ 闲时「开始生成」必须仍受 CanStart 管，不能被 SetBusyUI 无条件点亮。"""
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    # 没有时间线 → CanStart 返回 false
    App = fresh(rt, subs=0, with_timeline=False)
    App.SetBusyUI(App, False)
    en, ss = btn(App, "StartBtn")
    assert en is False, "没有时间线时「开始生成」被点亮了 —— CanStart 被绕过"
    assert C_DISABLED in ss, "没有时间线时「开始生成」不是灰的"
    print("PASS 闲时：无时间线 → 开始仍灰（CanStart 未被绕过）")


def case_idle_start_enables_with_clip():
    """有片段时间线 + 空闲相位 → 「开始生成」应当可点。"""
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = fresh(rt, subs=0, phase="done", with_timeline=True)
    App.SetBusyUI(App, False)
    en, ss = btn(App, "StartBtn")
    assert en is True, "有片段时间线却仍不可点：%s" % (App.S["startWhy"],)
    assert C_PRIMARY in ss, "可点态没换成 primary 配色：%s" % ss
    print("PASS 闲时：有片段时间线 → 开始可点+primary")


def case_has_subs_enables_actions():
    """有字幕时 适配/导出/写回 应当可点；没有时全部灰。"""
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = fresh(rt, subs=3)
    App.SetBusyUI(App, False)
    for bid in ("LandBtn", "TxtBtn", "UpdateSubsBtn"):
        en, _ss = btn(App, bid)
        assert en is True, "有字幕但 %s 仍不可点" % bid

    App2 = fresh(lupa.LuaRuntime(unpack_returned_tuples=False), subs=0)
    App2.SetBusyUI(App2, False)
    for bid in ("LandBtn", "TxtBtn", "UpdateSubsBtn"):
        en, ss = btn(App2, bid)
        assert en is False, "没字幕但 %s 却可点" % bid
        assert C_DISABLED in ss, "没字幕时 %s 没变灰" % bid
    print("PASS 字幕有无 → 适配/导出/写回 跟着亮灭")


def case_busy_locks_everything():
    """忙时除了「停止」，其余动作一律锁死。"""
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = fresh(rt, subs=3)
    App.SetBusyUI(App, True)
    for bid in ("StartBtn", "LandBtn", "TxtBtn", "UpdateSubsBtn", "CutBtn"):
        en, ss = btn(App, bid)
        assert en is False, "忙时 %s 仍可点" % bid
        assert C_DISABLED in ss, "忙时 %s 没变灰" % bid
    print("PASS 忙时：除停止外全部锁死+灰")


def case_undo_btn_gated():
    """撤销按钮：没东西可撤就灰，有栈或粗剪记录就亮。"""
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = fresh(rt, subs=3)
    App.RefreshUndoBtn(App)
    en, ss = btn(App, "UndoBtn")
    assert en is False, "没有可撤销内容时「撤销」仍可点"
    assert C_DISABLED in ss, "没有可撤销内容时「撤销」没变灰"

    # 压一栈
    App.S["undoStack"][1] = rt.table()
    App.RefreshUndoBtn(App)
    en, _ss = btn(App, "UndoBtn")
    assert en is True, "有撤销栈时「撤销」仍不可点"

    # 只有粗剪记录
    App2 = fresh(lupa.LuaRuntime(unpack_returned_tuples=False), subs=3)
    App2.S["lastCut"] = "rt/cut_pre_1.json"
    App2.RefreshUndoBtn(App2)
    en, _ss = btn(App2, "UndoBtn")
    assert en is True, "只有粗剪记录时「撤销」仍不可点"
    print("PASS 撤销按钮：无内容灰 / 有栈或粗剪记录亮")


def case_no_raw_enabled_writes():
    """★ 契约：运行时改按钮态必须走 BtnSet，不许再散写 .Enabled。

    唯一允许的直写是 BtnSet 自己内部那一行（o.Enabled = on）。
    ★ 2.0.5：断言原来写的是 `\\.Enabled\\s*=\\s*(true|false)`，只认字面量 ——
    而 FillSubTree 里三处写的是 `= has` / `= self:CanLand()`，全都漏过去了
    （那条契约其实一直是空跑）。现在匹配任何赋值，并且要求命中行就是
    BtnSet 内部那一行。
    """
    src = io.open(LUA, encoding="utf-8").read()
    hits = []
    for i, ln in enumerate(src.split("\n"), 1):
        s = ln.strip()
        if s.startswith("--"):        # 注释里提到写法不算违规
            continue
        if re.search(r"\.Enabled\s*=(?!=)", ln):
            hits.append((i, s))
    assert len(hits) == 1, "还有 %d 处直接写 Enabled：%s" % (len(hits), hits)
    assert re.search(r"o\.Enabled\s*=\s*on\b", hits[0][1]), \
        "唯一的那处 .Enabled 写必须落在 BtnSet 内部：%r" % (hits[0][1],)
    for bad in ("LandBtn.Enabled", "TxtBtn.Enabled", "UpdateSubsBtn.Enabled"):
        assert bad not in src, "改用 BtnSet：%s 还在直接写" % bad
    print("PASS 契约：Enabled 直写只剩 BtnSet 内部那一处")


def main():
    case_busy_lights_stop()
    case_idle_greys_stop()
    case_idle_start_still_gated()
    case_idle_start_enables_with_clip()
    case_has_subs_enables_actions()
    case_busy_locks_everything()
    case_undo_btn_gated()
    case_no_raw_enabled_writes()
    print("ALL BUSY-UI TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
