# -*- coding: utf-8 -*-
"""SRT → Resolve Transcription（路线 A 的验证工具，不碰插件）

用途
----
把一份 SRT 转成 `MediaPoolItem.SetTranscription()` 需要的结构，交给
Resolve 21.2.1 的「文本剪辑」直接使用 —— 也就是**用我们自己的中文识别结果，
驱动 Resolve 原生的文本剪辑（ripple/撤销都是它自己的）**。

    python make_transcription.py --srt 鞋子视频.srt --out t.json \
        --fps 30 --offset-frames 195

为什么需要 --offset-frames
--------------------------
SRT 的时间是从 0 开始的【时间线时间】；转录要的是【素材源时间】。
如果时间线上的片段从素材第 195 帧开始（`GetSourceStartFrame()`），
那么 源帧 = 195 + 时间线帧。多片段时间线请对每个片段分别生成。
实验阶段建议用一条**未剪过的时间线**，映射最干净。

粒度
----
默认按句成段（。！？… 收尾），句内每个 SRT 行算一个 word。
Resolve 的编辑粒度取决于 words：一条 8 字的行作为一个 word，删一次删 8 字；
等引擎把词级时间落盘后，这里可无缝换成真正的词。
"""
import io
import json
import os
import re
import sys

SENT_END = "。！？!?…"


def parse_srt(path):
    """返回 [(start_sec, end_sec, text)]。"""
    raw = io.open(path, encoding="utf-8-sig", errors="replace").read()
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for chunk in re.split(r"\n{2,}", raw):
        lines = [ln for ln in chunk.split("\n") if ln.strip()]
        if not lines:
            continue
        ti = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if ti is None:
            continue
        a, _, b = lines[ti].partition("-->")
        s, e = _sec(a), _sec(b)
        if s is None or e is None:
            continue
        text = " ".join(" ".join(lines[ti + 1:]).split())
        if not text:
            continue
        out.append((s, e, text))
    return out


def _sec(x):
    x = (x or "").strip().split()[0] if (x or "").strip() else ""
    hms = x.replace(",", ".").split(":")
    if len(hms) != 3:
        return None
    try:
        return int(hms[0]) * 3600 + int(hms[1]) * 60 + float(hms[2])
    except ValueError:
        return None


def fmt_tc(frame, fps):
    """帧号 → HH:MM:SS:FF（非丢帧）。"""
    f = max(0, int(round(frame)))
    fps_i = max(1, int(round(fps)))
    return "%02d:%02d:%02d:%02d" % (
        f // (3600 * fps_i) % 100,
        f // (60 * fps_i) % 60,
        f // fps_i % 60,
        f % fps_i,
    )


def build_segments(cues, fps, offset_frames, tc_base_frames, mode="sentence",
                   gap=0.55, max_chars=28):
    """cues → Resolve segments。

    ★ 断句不能只靠标点：这个项目常用「去标点=全部」，SRT 里一个句号都没有，
      只按标点切会得到"一整段 111 个词"的巨型 segment（实测）。
      所以三条规则任一命中就换段：
        ① 字幕之间停顿 ≥ gap（默认 0.55s）—— 语义断点的最好近似；
        ② 当前段字数 ≥ max_chars（默认 28）—— 防止一句不停地说下去；
        ③ 文本以句末标点结尾（有标点时优先用它）。
    """
    groups = []
    cur = []
    for s, e, t in cues:
        if mode != "line" and cur:
            prev_end = cur[-1][1]
            cur_len = sum(len(x[2]) for x in cur)
            if (s - prev_end) >= gap or cur_len >= max_chars:
                groups.append(cur)
                cur = []
        cur.append((s, e, t))
        if t and t[-1] in SENT_END:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)

    out = []
    prev_end = -1
    for group in groups:
        words = []
        for s, e, t in group:
            f0 = tc_base_frames + int(round(s * fps)) + offset_frames
            f1 = tc_base_frames + int(round(e * fps)) + offset_frames
            f0 = max(f0, prev_end + 1 if prev_end >= 0 else f0)
            if f1 <= f0:
                f1 = f0 + 1
            words.append({"start": fmt_tc(f0, fps), "end": fmt_tc(f1, fps),
                          "text": t})
            prev_end = f1
        if not words:
            continue
        out.append({
            "start": words[0]["start"],
            "end": words[-1]["end"],
            "text": "".join(w["text"] for w in words),
            "words": words,
        })
    return out


def validate(segs, fps):
    """按官方要求自检：升序、不重叠、段与词非空。返回问题列表。"""
    issues = []
    if not segs:
        issues.append("segments 为空")
        return issues
    prev = -1
    for i, sg in enumerate(segs):
        if not str(sg.get("text") or "").strip():
            issues.append("第 %d 段 text 为空" % (i + 1))
        ws = sg.get("words") or []
        if not ws:
            issues.append("第 %d 段没有 words" % (i + 1))
            continue
        for w in ws:
            if not str(w.get("text") or "").strip():
                issues.append("第 %d 段有空 word" % (i + 1))
            f0 = tc_to_frame(w["start"], fps)
            f1 = tc_to_frame(w["end"], fps)
            if f1 <= f0:
                issues.append("第 %d 段 word 结束不大于开始" % (i + 1))
            if f0 < prev:
                issues.append("第 %d 段 word 与前一个重叠/倒退" % (i + 1))
            prev = max(prev, f1)
    return issues


def tc_to_frame(tc, fps):
    h, m, s, f = [int(x) for x in tc.split(":")]
    return ((h * 60 + m) * 60 + s) * int(round(fps)) + f


def main():
    args = sys.argv[1:]
    if "--srt" not in args or "--out" not in args:
        print(__doc__)
        return 2
    kv = {}
    for i, a in enumerate(args):
        if a.startswith("--") and i + 1 < len(args):
            kv[a[2:]] = args[i + 1]
    srt = kv["srt"]
    out = kv["out"]
    fps = float(kv.get("fps", 30))
    offset = int(kv.get("offset-frames", 0))
    base = int(kv.get("tc-base-frames", 0))
    mode = kv.get("mode", "sentence")
    lang = kv.get("language", "zh-CN")
    gap = float(kv.get("gap", 0.55))
    max_chars = int(kv.get("max-chars", 28))

    cues = parse_srt(srt)
    if not cues:
        print("!! SRT 里没有解析到条目：%s" % srt)
        return 1
    segs = build_segments(cues, fps, offset, base, mode, gap, max_chars)
    issues = validate(segs, fps)
    doc = {"language": lang, "segments": segs}
    io.open(out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(doc, ensure_ascii=False, indent=1))

    print("SRT      : %s" % srt)
    print("条目     : %d 条 cue → %d 段 / %d 个 word"
          % (len(cues), len(segs), sum(len(s["words"]) for s in segs)))
    print("时间映射 : 源帧 = %d + round(t×%.3f) + %d" % (offset, fps, base))
    print("首段     : %s → %s  %s"
          % (segs[0]["start"], segs[0]["end"], segs[0]["text"][:24]))
    print("末段     : %s → %s  %s"
          % (segs[-1]["start"], segs[-1]["end"], segs[-1]["text"][:24]))
    print("输出     : %s" % out)
    if issues:
        print("!! 自检 %d 处问题（前 5 条）：" % len(issues))
        for s in issues[:5]:
            print("   - " + s)
        return 1
    print("自检通过（升序 / 不重叠 / 非空）")
    print("\n下一步：在 Resolve 里运行 apply_transcription.py 应用它。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
