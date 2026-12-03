# -*- coding: utf-8 -*-
"""落轨幂等：「轨道已覆盖 → 只对账，不重贴」（2.0.5 回归）

要锁住的行为：
    ① 专用轨（边车 owned）已完整覆盖 SRT 时，`reconcile_if_complete` 返回结果，
       调用方据此跳过 import / AppendToTimeline —— 再点「适配字幕」不会移动任何字幕；
    ② 轨道缺条目（覆盖不完整）→ 返回 None，交回"清空+重挂"；
    ③ owned=False（混了用户字幕）→ 返回 None，绝不整轨对账；
    ④ 对账后边车被回写（count / spans 与实际一致），下次定位不会拿到旧数据。

背景：14:06 那次「适配字幕/粗剪重挂」把 91 条字幕整体右移 6067 帧（一个素材长度），
根因就是"轨道已经是对的，却仍清空重贴"。这里锁死"覆盖完整就不再重贴"。
"""
import importlib.util
import io
import json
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
    spec = importlib.util.spec_from_file_location("land_under_test2", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Item:
    def __init__(self, s, e, text, uid):
        self.s, self.e, self.text, self.uid = s, e, text, uid

    def GetStart(self):
        return self.s

    def GetEnd(self):
        return self.e

    def GetName(self):
        return self.text

    def SetName(self, t):
        self.text = t
        return True

    def GetUniqueId(self):
        return self.uid


class TL:
    def __init__(self, items, name="UITest"):
        self.items = list(items)
        self.name = name
        self.deleted = []

    def GetName(self):
        return self.name

    def GetTrackCount(self, kind):
        return 1

    def GetItemListInTrack(self, kind, idx):
        return list(self.items)

    def DeleteClips(self, clips, ripple):
        self.deleted.extend(clips)
        for c in clips:
            if c in self.items:
                self.items.remove(c)
        return True


def write_sidecar(srt_path, owned=True, spans=((30, 60), (90, 120), (150, 180))):
    p = srt_path + ".landed.json"
    io.open(p, "w", encoding="utf-8").write(json.dumps({
        "track": 1, "spans": [list(x) for x in spans],
        "owned": owned, "tl": "UITest", "count": len(spans), "ver": 2,
    }, ensure_ascii=False))
    return p


def main():
    m = load_mod()
    tmp = os.path.join(ROOT, "_tmp_land_reconcile.srt")
    side = tmp + ".landed.json"
    io.open(tmp, "w", encoding="utf-8").write(SRT)
    fails = []
    try:
        fps = 30.0
        a = Item(30, 60, "你好", "a")
        b = Item(90, 120, "世界", "b")
        c = Item(150, 180, "再見", "c")      # 文本不同 → 应改名
        extra = Item(600, 630, "已删的行", "x")  # SRT 没有 → 应删
        tl = TL([a, b, c, extra])
        write_sidecar(tmp)

        r = m.reconcile_if_complete(tl, tmp, tmp, fps)
        if not r:
            fails.append("完整覆盖时应返回对账结果，实际 None")
        else:
            if r.get("method") != "reconcile":
                fails.append("method 应为 reconcile，实际 %r" % (r.get("method"),))
            if r.get("placed") != 3:
                fails.append("placed 期望 3，实际 %r" % (r.get("placed"),))
            if r.get("cleared_old") != 1:
                fails.append("cleared_old 期望 1，实际 %r" % (r.get("cleared_old"),))
            if r.get("renamed") != 1:
                fails.append("renamed 期望 1，实际 %r" % (r.get("renamed"),))
            if r.get("aligned") is not True:
                fails.append("首条对得上时 aligned 应为 True")
            if r.get("first") != 30 or r.get("srt_first") != 30:
                fails.append("first/srt_first 期望 30/30，实际 %r/%r"
                             % (r.get("first"), r.get("srt_first")))
        if extra in tl.items:
            fails.append("多余条目没删掉")
        if c.text != "再见":
            fails.append("文本没更新：%r" % c.text)
        if any((i.s, i.e) != exp for i, exp in ((a, (30, 60)), (b, (90, 120)), (c, (150, 180)))):
            fails.append("留下来的条目被移动了")

        # 边车应被回写：count=3，spans=3 条
        d = json.load(io.open(side, encoding="utf-8"))
        if d.get("count") != 3 or len(d.get("spans") or []) != 3:
            fails.append("边车没回写：count=%r spans=%r"
                         % (d.get("count"), len(d.get("spans") or [])))

        # ② 缺一条 → 覆盖不完整 → None
        tl2 = TL([a, b])
        write_sidecar(tmp, spans=((30, 60), (90, 120)))
        if m.reconcile_if_complete(tl2, tmp, tmp, fps) is not None:
            fails.append("覆盖不完整时应返回 None")

        # ③ owned=False → None（绝不整轨对账）
        tl3 = TL([a, b, c])
        write_sidecar(tmp, owned=False)
        if m.reconcile_if_complete(tl3, tmp, tmp, fps) is not None:
            fails.append("owned=False 时应返回 None")

        if fails:
            print("!!! 落轨幂等 %d 处不符合预期 !!!" % len(fails))
            for f in fails:
                print("  - " + f)
            return 1
        print("PASS 落轨幂等：覆盖完整只对账（不重贴）/ 缺条目回退 / owned=False 拒绝 / 边车回写")
        return 0
    finally:
        for p in (tmp, side):
            try:
                os.remove(p)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
