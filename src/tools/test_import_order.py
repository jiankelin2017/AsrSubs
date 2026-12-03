# -*- coding: utf-8 -*-
"""媒体池导入顺序（2.0.5 回归）

要锁住的行为：
    ① 同名旧字幕项必须在【导入成功之后】才删。
       改前是先 DeleteClips(stale) 再导入 —— 三条导入通路全失败时，
       旧项已经没了，时间线上引用它的字幕会失去来源。
    ② 导入失败时【不许】删旧项（宁可留着旧的，也不能两头空）。
    ③ 成功时要删掉旧项、保留刚拿到的这一个（按 UniqueId 区分）。

不连 DaVinci：land_subtitle 的模块级只有标准库导入，可以直接 import；
媒体池 / 文件夹 / 条目都用假对象，sleep 与临时副本打桩。
"""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "land_subtitle.py")


def load_mod():
    spec = importlib.util.spec_from_file_location("land_subtitle_under_test", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Clip:
    def __init__(self, name, uid):
        self.name, self.uid = name, uid

    def GetName(self):
        return self.name

    def GetUniqueId(self):
        return self.uid


class Folder:
    def __init__(self, clips):
        self.clips = clips

    def GetClipList(self):
        return self.clips

    def GetSubFolderList(self):
        return []


class MP:
    """events 记调用顺序：("import",) / ("delete", [uid...])。"""

    def __init__(self, old_clips, import_results):
        self.root = Folder(old_clips)
        self.results = list(import_results)
        self.events = []

    def GetRootFolder(self):
        return self.root

    def ImportMedia(self, src):
        self.events.append(("import",))
        r = self.results.pop(0) if self.results else []
        if isinstance(r, Exception):
            raise r
        return r

    def DeleteClips(self, clips):
        self.events.append(("delete", [c.GetUniqueId() for c in clips]))

    def SetCurrentFolder(self, folder):
        pass

    def RefreshFolders(self):
        pass


def main():
    m = load_mod()
    m.time.sleep = lambda *a: None          # 别真的等 IMPORT_*
    m._retry_copy = lambda p, a: None        # 第二轮仍用原路径
    m._is_subtitle_clip = lambda c, p: True  # 旧项都算"同名旧字幕"

    fails = []
    old = Clip("123", "old")

    # ① 导入成功 → 先 import，再 delete(old)，返回值是新项
    mp = MP([old], [[Clip("123", "new")]])
    item, base = m.import_to_pool(mp, r"D:\x\123.srt")
    if item.GetUniqueId() != "new":
        fails.append("应返回刚导入的新项，实际 %r" % (item.GetUniqueId(),))
    if base != "123":
        fails.append("基名应为 123，实际 %r" % (base,))
    if mp.events[:1] != [("import",)]:
        fails.append("第一次动作应该是 import，实际 %r" % (mp.events[:1],))
    dels = [e for e in mp.events if e[0] == "delete"]
    if len(dels) != 1 or dels[0][1] != ["old"]:
        fails.append("导入成功后应只删旧项 old，实际 %r" % (dels,))

    # ② 导入全失败 → 抛错，且【一次都不许删】
    mp2 = MP([old], [[], [], []])
    try:
        m.import_to_pool(mp2, r"D:\x\123.srt")
        fails.append("三条通路都失败时应该抛错")
    except RuntimeError:
        pass
    if any(e[0] == "delete" for e in mp2.events):
        fails.append("导入失败时不许删旧项，实际 %r" % (mp2.events,))

    # ③ 导入抛异常 → 同样不许删
    mp3 = MP([old], [RuntimeError("boom"), RuntimeError("boom"), RuntimeError("boom")])
    try:
        m.import_to_pool(mp3, r"D:\x\123.srt")
        fails.append("导入异常时应该抛错")
    except RuntimeError:
        pass
    if any(e[0] == "delete" for e in mp3.events):
        fails.append("导入异常时不许删旧项，实际 %r" % (mp3.events,))

    # ④ 没有旧项时：只 import，不产生 delete
    mp4 = MP([], [[Clip("123", "new")]])
    m.import_to_pool(mp4, r"D:\x\123.srt")
    if any(e[0] == "delete" for e in mp4.events):
        fails.append("没有旧项时不该调用 DeleteClips")

    # ⑤ Resolve 按路径去重：ImportMedia 把【旧项】原样返回 → 必须删旧重导。
    #    真机症状：SRT 已删到 72 行，重挂却落了 91 条（旧内容），粗剪后字幕对不上。
    mp5 = MP([Clip("123", "old")], [[Clip("123", "old")], [Clip("123", "new")]])
    item5, _ = m.import_to_pool(mp5, r"D:\x\123.srt")
    if item5.GetUniqueId() != "new":
        fails.append("去重返回旧项时应删旧重导，实际 %r" % (item5.GetUniqueId(),))
    if not any(e[0] == "delete" and "old" in e[1] for e in mp5.events):
        fails.append("去重场景应删掉旧项 old，实际 %r" % (mp5.events,))

    if fails:
        print("!!! 导入顺序 %d 处不符合预期 !!!" % len(fails))
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS 导入顺序：先导入后删旧、失败不删、新项保留")
    return 0


if __name__ == "__main__":
    sys.exit(main())
