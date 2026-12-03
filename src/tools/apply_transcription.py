# -*- coding: utf-8 -*-
"""把 make_transcription.py 生成的 JSON 应用到一个媒体池项上（路线 A 验证）

在 Resolve 正在运行时执行（Studio 版才支持 SetTranscription）：

    python apply_transcription.py --json t.json            # 应用到时间线首个视频片段的素材
    python apply_transcription.py --json t.json --dry-run  # 只看计划，不改
    python apply_transcription.py --json t.json --item "鞋子视频.mp4"

做完后打开 Resolve 的「文本」面板（Text），看是否显示我们注入的中文文本、
删一句画面是否跟着 ripple。这一步就是路线 A 的可行性验证。

注意：转录是**按素材**存的（timeline 的转录由各片段的转录生成），
所以这里设的是片段背后的 MediaPoolItem，而不是时间线本身。
"""
import json
import os
import sys

API = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
LIB_CANDIDATES = [
    r"D:\DaVinci Resolve\fusionscript.dll",
    r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll",
    r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Fusion\fusionscript.dll",
    r"C:\Program Files\Blackmagic Design\DaVinci Resolve Studio\fusionscript.dll",
    r"D:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll",
]


def connect():
    lib = next((p for p in LIB_CANDIDATES if os.path.exists(p)), None)
    if not lib:
        return None
    os.environ["RESOLVE_SCRIPT_API"] = API
    os.environ["RESOLVE_SCRIPT_LIB"] = lib
    mods = os.path.join(API, "Modules")
    if mods not in sys.path:
        sys.path.insert(0, mods)
    try:
        import DaVinciResolveScript as dvr
        return dvr.scriptapp("Resolve")
    except Exception as e:
        print("连接 Resolve 失败：%s" % e)
        return None


def first_item(tl):
    for kind in ("video", "audio"):
        try:
            n = tl.GetTrackCount(kind) or 0
        except Exception:
            n = 0
        for i in range(1, n + 1):
            try:
                items = tl.GetItemListInTrack(kind, i) or []
            except Exception:
                items = []
            if items:
                return kind, i, items[0]
    return None, 0, None


def pick_item(tl, want_name):
    kind, track, it = first_item(tl)
    if it is None:
        return None, None
    if not want_name:
        return it, "%s%d" % (kind, track)
    try:
        n = tl.GetTrackCount("video") or 0
    except Exception:
        n = 0
    for i in range(1, n + 1):
        for cand in (tl.GetItemListInTrack("video", i) or []):
            try:
                mi = cand.GetMediaPoolItem()
                if mi and want_name in (mi.GetName() or ""):
                    return cand, "video%d" % i
            except Exception:
                pass
    return it, "%s%d（未匹配到 %s，退回首个）" % (kind, track, want_name)


def main():
    args = sys.argv[1:]
    kv = {}
    for i, a in enumerate(args):
        if a.startswith("--"):
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                kv[a[2:]] = args[i + 1]
            else:
                kv[a[2:]] = True
    if "json" not in kv:
        print(__doc__)
        return 2
    doc = json.load(open(kv["json"], encoding="utf-8"))
    segs = doc.get("segments") or []
    if not segs:
        print("!! JSON 里没有 segments")
        return 1

    r = connect()
    if not r:
        print("!! 连不上 Resolve（先打开它，并确认是 Studio 版）")
        return 1
    pm = r.GetProjectManager()
    proj = pm.GetCurrentProject() if pm else None
    tl = proj.GetCurrentTimeline() if proj else None
    if not tl:
        print("!! 当前没有打开的时间线")
        return 1

    item, where = pick_item(tl, kv.get("item"))
    if item is None:
        print("!! 时间线上没有视频/音频片段")
        return 1
    mi = item.GetMediaPoolItem()
    if not mi:
        print("!! 取不到媒体池项")
        return 1

    try:
        name = mi.GetName()
    except Exception:
        name = "?"
    try:
        ssf = int(round(float(item.GetSourceStartFrame() or 0)))
    except Exception:
        ssf = -1
    try:
        t0 = tl.GetStartTimecode()
    except Exception:
        t0 = "?"
    try:
        fps = float(tl.GetSetting("timelineFrameRate") or 0)
    except Exception:
        fps = 0.0

    print("时间线   : %s（起始 TC %s，fps %s）" % (tl.GetName(), t0, fps))
    print("片段     : %s，源起始帧 %s" % (where, ssf))
    print("媒体项   : %s" % name)
    print("转录     : %d 段 / %d 个 word，首段 %s → %s"
          % (len(segs), sum(len(s.get("words") or []) for s in segs),
             segs[0].get("start"), segs[0].get("end")))
    if ssf > 0:
        print("          提示：片段源起始帧 %d ≠ 0 —— 生成 JSON 时 --offset-frames 应为 %d"
              % (ssf, ssf))
    if kv.get("dry-run"):
        print("（dry-run：未写入）")
        return 0

    ok = False
    try:
        ok = bool(mi.SetTranscription(doc))
    except Exception as e:
        print("!! SetTranscription 异常：%s" % e)
        return 1
    print("SetTranscription → %s" % ok)
    if not ok:
        print("   常见原因：非 Studio 版 / segments 不合规 / 媒体项被占用")
        return 1

    # 回读确认
    try:
        back = mi.GetTranscription() or {}
        bs = back.get("segments") or []
        print("回读     : %d 段，首段 %s → %s  %s"
              % (len(bs), (bs[0].get("start") if bs else "?"),
                 (bs[0].get("end") if bs else "?"),
                 ((bs[0].get("text") or "")[:24] if bs else "")))
        if not bs:
            print("!! 回读为空：Resolve 可能没接受这份转录")
            return 1
    except Exception as e:
        print("回读异常（不一定失败）：%s" % e)

    print("\n下一步：打开 Resolve 的「文本」面板，确认文本出现且时间对齐；")
    print("        在里面删一句，看画面是否跟着 ripple、字幕轨是否同步。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
