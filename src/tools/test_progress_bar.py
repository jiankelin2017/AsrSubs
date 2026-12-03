# -*- coding: utf-8 -*-
"""进度条回归（2.0.5 新增）

要锁住的行为：

  ① 空闲（idle / done / error）时进度条必须是空白占位，不能留一条 100% 的条；
  ② 只有 recognizing 相位才画条 —— 落轨/粗剪/导出都是秒级任务、没有真实
     百分比，摆一条假条会让人以为卡住；
  ③ 百分比越界（负数 / >100）要夹紧，不能画出 30 格或负数的条；
  ④ 条的总格数恒为 PROG_CELLS（24），换了百分比只改变填充比例；
  ⑤ 控件缺失时安静返回，不抛错（与 test_nil_safety 同一套契约）；
  ⑥ 文本没变时不重复赋值（500ms 一拍，避免无谓重排）。

背景：2.0.3 删「运行行」时把进度条一起删了，2.0.5 恢复。恢复的方式是
Label + █/░ 字符（理由见源码 App:RefreshProgress 的注释），所以这里
按字符数断言，而不是查控件属性。
"""
import io
import os
import re
import sys

import lupa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUA = os.path.join(ROOT, "AsrSubs.lua")

FULL = "\u2588"    # █
EMPTY = "\u2591"   # ░
CELLS = 24


def load_app(rt):
    src = io.open(LUA, encoding="utf-8").read()
    src = re.sub(r'if resolve == nil and type\(Resolve\) == "function" then'
                 r'[\s\S]*$', "", src)
    src += "\nreturn App\n"
    return rt.execute(src)


def mk_items(rt, ids):
    t = rt.table()
    for i in ids:
        o = rt.table()
        for k in ("Text", "ToolTip", "StyleSheet", "Visible", "Enabled"):
            o[k] = ""
        o["Enabled"] = True
        o["Visible"] = True
        t[i] = o
    return t


def base_state(rt, App, with_prog=True):
    App.S["subs"] = rt.table()
    App.S["srt"] = ""
    App.S["phase"] = "idle"
    App.S["pct"] = 0
    App.S["progText"] = None
    App.S["cfg"] = rt.table()
    App.S["pathBad"] = rt.table()
    App.S["undoStack"] = rt.table()
    App.S["cuts"] = rt.table()
    App.S["logLines"] = rt.table()
    ids = ["ProgBar", "NextHint", "StartBtn", "StopBtn"] if with_prog else ["NextHint"]
    App.S["items"] = mk_items(rt, ids)
    App.S["winSet"] = None
    App.tlName = "UITest"
    App.timeline = None
    # ETA 是另一套逻辑（有独立测试口径），这里桩成固定串，只验拼接
    App.EtaText = rt.eval('function(self, pct) return "，约剩 40 秒" end')
    App.Log = rt.eval("function(self, s) end")
    App.Status = rt.eval("function(self, s) end")


def prog_text(App):
    v = App.S["items"]["ProgBar"]["Text"]
    return "" if v is None else str(v)


def refresh(App):
    App.RefreshProgress(App)
    return prog_text(App)


def count_chars(s, ch):
    return s.count(ch)


def main():
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    App = load_app(rt)
    base_state(rt, App)

    fails = []

    def check(label, got, want):
        if got != want:
            fails.append("%s\n      期望 %r\n      实际 %r" % (label, want, got))

    # ── ① 空闲相位一律空白占位 ──────────────────────────────
    for ph in ("idle", "done", "error"):
        App.S["phase"] = ph
        App.S["pct"] = 100
        App.S["progText"] = None
        check("%s 相位应空白" % ph, refresh(App), " ")

    # ── ② 非 recognizing 的忙态也不画条 ─────────────────────
    for ph in ("landing", "cutting", "exporting", "importing", "syncing"):
        App.S["phase"] = ph
        App.S["pct"] = 60
        App.S["progText"] = None
        check("%s 相位不画条" % ph, refresh(App), " ")

    # ── ③ recognizing 下按百分比填格 ────────────────────────
    App.S["phase"] = "recognizing"
    cases = [
        (0, 0),
        (50, 12),
        (100, CELLS),
        (-5, 0),       # 负数夹到 0
        (250, CELLS),  # 超 100 夹到 100
        (33, 8),       # 33% * 24 = 7.92 → 8
    ]
    for pct, want_fill in cases:
        App.S["pct"] = pct
        App.S["progText"] = None
        txt = refresh(App)
        got_full = count_chars(txt, FULL)
        got_empty = count_chars(txt, EMPTY)
        if got_full != want_fill:
            fails.append("pct=%s 填充格数：期望 %d，实际 %d（%r）"
                         % (pct, want_fill, got_full, txt))
        if got_full + got_empty != CELLS:
            fails.append("pct=%s 总格数：期望 %d，实际 %d（%r）"
                         % (pct, CELLS, got_full + got_empty, txt))

    # ── ④ 百分比数字与 ETA 都在文本里 ───────────────────────
    App.S["phase"] = "recognizing"
    App.S["pct"] = 42
    App.S["progText"] = None
    txt = refresh(App)
    if "42%" not in txt:
        fails.append("pct=42 文本缺百分比：%r" % (txt,))
    if "约剩 40 秒" not in txt:
        fails.append("pct=42 文本缺 ETA：%r" % (txt,))

    # pct=0 时不算 ETA（还没开始，估出来没意义）
    App.S["pct"] = 0
    App.S["progText"] = None
    txt0 = refresh(App)
    if "约剩" in txt0:
        fails.append("pct=0 不该显示 ETA：%r" % (txt0,))

    # ── ④b 导出音频（rendering）也要画条：读 lastPct，不读识别用的 pct ──
    App.S["phase"] = "rendering"
    App.S["pct"] = 99
    App.S["lastPct"] = 25
    App.S["progText"] = None
    txt_r = refresh(App)
    if count_chars(txt_r, FULL) != 6:      # 25% * 24 = 6
        fails.append("rendering 25%% 填充格数：期望 6，实际 %d（%r）"
                     % (count_chars(txt_r, FULL), txt_r))
    if "导出音频" not in txt_r:
        fails.append("rendering 文本缺阶段名：%r" % (txt_r,))
    if "99%" in txt_r:
        fails.append("rendering 误用了识别用的 pct：%r" % (txt_r,))
    # 0%：不画实心格，但必须说明在导出（排队 / 准备中）
    App.S["lastPct"] = 0
    App.S["progText"] = None
    txt_r0 = refresh(App)
    if count_chars(txt_r0, FULL) != 0 or "导出音频" not in txt_r0:
        fails.append("rendering 0%% 应全空且带阶段名：%r" % (txt_r0,))

    # ── ⑤ 控件缺失不抛错 ────────────────────────────────────
    App.S["phase"] = "recognizing"
    App.S["pct"] = 50
    App.S["items"] = None
    try:
        App.RefreshProgress(App)
    except Exception as e:
        fails.append("items=nil 时抛错：%s" % (str(e).strip(),))

    base_state(rt, App, with_prog=False)   # 只有 NextHint，没有 ProgBar
    App.S["phase"] = "recognizing"
    App.S["pct"] = 50
    try:
        App.RefreshProgress(App)
    except Exception as e:
        fails.append("缺 ProgBar 时抛错：%s" % (str(e).strip(),))

    # ── ⑥ 文本没变不重复写 ──────────────────────────────────
    base_state(rt, App)
    App.S["phase"] = "recognizing"
    App.S["pct"] = 50
    App.S["progText"] = None
    refresh(App)
    # 人为把控件文本改脏，再刷一次同样的 pct：因为缓存命中，不应写回
    App.S["items"]["ProgBar"]["Text"] = "SENTINEL"
    App.RefreshProgress(App)
    if prog_text(App) != "SENTINEL":
        fails.append("文本未变时不该重写控件（缓存失效了）")

    if fails:
        print("!!! 进度条 %d 处不符合预期 !!!" % len(fails))
        for f in fails:
            print("  - " + f)
        return 1

    print("PASS 进度条：空闲/非识别忙态为空白，识别态按百分比填格（24 格）")
    print("PASS 导出音频按 lastPct 填格、0%% 全空、不误用识别 pct")
    print("PASS 越界夹紧、百分比与 ETA 拼接、控件缺失不抛错、同值不重写")
    return 0


if __name__ == "__main__":
    sys.exit(main())
