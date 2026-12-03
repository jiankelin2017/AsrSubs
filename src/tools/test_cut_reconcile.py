# -*- coding: utf-8 -*-
"""粗剪字幕「原地对账」（2.0.5 回归）

要锁住的行为：
    ① 时间码能在 SRT 里找到的条目 → 留在原位，**一帧都不移动**；
    ② 找不到的（用户删掉的行、以及被错误重挂到别处的副本）→ 删除；
    ③ 文本变了 → 用 SetName 更新，不改时间；
    ④ 整个函数不调用任何追加/插入接口（不重挂 = 不会整轨平移）。

真机背景：粗剪重挂后 91 条全落在 6319~12129 帧，比原位置右移 6067 帧
（一个素材长度），于是"字幕和视频对不上"。改为对账后从根上消除平移。
"""
import importlib.util
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "land_subtitle.py")

SRT = """1
00:00:01,000 --> 00:00:02,000
你好

2
00:00:03,000 --> 00:00:04,000
世界

3
00:00:05,000 --> 00:00:06,000
再见
"""


def load_mod():
    spec = importlib.util.spec_from_file_location("land_under_test", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Item:
    def __init__(self, s, e, text):
        self.s, self.e, self.text = s, e, text
        self.moved = False

    def GetStart(self):
        return self.s

    def GetEnd(self):
        return self.e

    def GetName(self):
        return self.text

    def SetName(self, t):
        self.text = t
        return True


class TL:
    def __init__(self, items):
        self.items = list(items)
        self.deleted = []

    def GetItemListInTrack(self, kind, idx):
        return list(self.items)

    def DeleteClips(self, clips, ripple):
        self.deleted.extend(clips)
        for c in clips:
            if c in self.items:
                self.items.remove(c)
        return True


def main():
    m = load_mod()
    tmp = os.path.join(ROOT, "_tmp_cut_reconcile.srt")
    io.open(tmp, "w", encoding="utf-8").write(SRT)
    try:
        fps = 30.0
        keep1 = Item(30, 60, "你好")
        keep2 = Item(90, 120, "世界")
        keep3 = Item(150, 180, "再見")          # 文本与 SRT 不同 → 应改名
        stale = Item(600, 630, "已删掉的行")     # SRT 里没有 → 应删
        shifted = Item(6319, 6348, "你好")       # 被错误重挂到 +202s → 应删
        tl = TL([keep1, keep2, keep3, stale, shifted])

        kept, removed, renamed = m.reconcile_track_subs(tl, 1, tmp, fps)

        fails = []
        if kept != 3:
            fails.append("保留条数：期望 3，实际 %d" % kept)
        if removed != 2:
            fails.append("删除条数：期望 2，实际 %d" % removed)
        if renamed != 1:
            fails.append("改名条数：期望 1，实际 %d" % renamed)
        if keep3.text != "再见":
            fails.append("文本没被更新：%r" % keep3.text)
        if any((i.s, i.e) != exp for i, exp in
               ((keep1, (30, 60)), (keep2, (90, 120)), (keep3, (150, 180)))):
            fails.append("留下来的条目被移动了")
        if stale in tl.items or shifted in tl.items:
            fails.append("该删的条目没删掉")
        if len(tl.deleted) != 2:
            fails.append("DeleteClips 调用条数：期望 2，实际 %d" % len(tl.deleted))

        # 源码契约：对账函数里不许出现追加/插入
        src = io.open(SRC, encoding="utf-8").read()
        start = src.index("def reconcile_track_subs")
        end = src.index("def clear_our_subtitle_items")
        body = src[start:end]
        for banned in ("AppendToTimeline", "InsertIntoTimeline", "import_to_pool"):
            if banned in body:
                fails.append("对账函数里出现了 %s（会重新落轨 → 可能平移）" % banned)

        if fails:
            print("!!! 粗剪字幕对账 %d 处不符合预期 !!!" % len(fails))
            for f in fails:
                print("  - " + f)
            return 1
        print("PASS 粗剪字幕对账：保留原位 / 删除多余 / 更新文本 / 不重挂")
        return 0
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
