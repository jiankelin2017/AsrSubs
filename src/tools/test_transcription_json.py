# -*- coding: utf-8 -*-
"""SRT → Resolve Transcription 的转换自检（路线 A 的验证工具）

锁住三件事：
    ① 时间码换算：源帧 = offset + round(t×fps)，且输出严格升序、不重叠；
    ② 断句：没有标点（「去标点=全部」）时按停顿/字数分段，不能变成一整段；
    ③ 结构合规：每段有 words、每个 word 有非空 text（SetTranscription 的硬要求）。
"""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "make_transcription.py")


def load():
    spec = importlib.util.spec_from_file_location("mk_tr", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


SRT_NO_PUNCT = """1
00:00:01,000 --> 00:00:02,000
你看看

2
00:00:02,040 --> 00:00:03,000
全部不渗出水啊

3
00:00:03,040 --> 00:00:04,000
看看

4
00:00:05,000 --> 00:00:06,000
然后我给你拿出来
"""

SRT_PUNCT = """1
00:00:01,000 --> 00:00:02,000
你看看。

2
00:00:02,040 --> 00:00:03,000
全部不渗出水啊。
"""


def main():
    m = load()
    fails = []
    fps, off = 30.0, 195

    cues = m.parse_srt_text(SRT_NO_PUNCT) if hasattr(m, "parse_srt_text") else None
    if cues is None:
        # 工具里 parse_srt 读文件；测试用临时文件走同一条路
        import io
        tmp = os.path.join(ROOT, "_tmp_tr.srt")
        io.open(tmp, "w", encoding="utf-8").write(SRT_NO_PUNCT)
        try:
            cues = m.parse_srt(tmp)
        finally:
            os.remove(tmp)
    segs = m.build_segments(cues, fps, off, 0, "sentence", gap=0.5, max_chars=12)

    if len(segs) < 2:
        fails.append("无标点时没有按停顿/字数分段（段数=%d）" % len(segs))
    # 首帧：195 + 30 = 225 → 00:00:07:15
    want = m.fmt_tc(off + 30, fps)
    if segs and segs[0]["start"] != want:
        fails.append("首段时间码：期望 %s，实际 %s" % (want, segs[0]["start"]))

    prev = -1
    for i, sg in enumerate(segs):
        if not sg["text"].strip():
            fails.append("第 %d 段 text 为空" % (i + 1))
        for w in sg["words"]:
            if not str(w.get("text") or "").strip():
                fails.append("第 %d 段有空 word" % (i + 1))
            f0 = m.tc_to_frame(w["start"], fps)
            f1 = m.tc_to_frame(w["end"], fps)
            if f1 <= f0:
                fails.append("第 %d 段 word 时长非正" % (i + 1))
            if f0 < prev:
                fails.append("第 %d 段时间倒退/重叠" % (i + 1))
            prev = max(prev, f1)

    issues = m.validate(segs, fps)
    if issues:
        fails.append("validate 报问题：%s" % issues[:3])

    # 有标点时按句切
    import io
    tmp = os.path.join(ROOT, "_tmp_tr2.srt")
    io.open(tmp, "w", encoding="utf-8").write(SRT_PUNCT)
    try:
        cues2 = m.parse_srt(tmp)
    finally:
        os.remove(tmp)
    segs2 = m.build_segments(cues2, fps, 0, 0, "sentence", gap=5.0, max_chars=999)
    if len(segs2) != 2:
        fails.append("有标点时应按句切 2 段，实际 %d" % len(segs2))

    if fails:
        print("!!! 转录 JSON %d 处不符合预期 !!!" % len(fails))
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS 转录 JSON：时间码换算 / 无标点分段 / 升序不重叠 / 结构合规 / 按句切分")
    return 0


if __name__ == "__main__":
    sys.exit(main())
