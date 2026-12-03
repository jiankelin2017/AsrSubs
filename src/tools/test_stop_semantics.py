# -*- coding: utf-8 -*-
"""停止语义：心跳解析与新鲜度（2.0.5 回归）

要锁住的行为：
    ① asr_hb.txt 的 JSON / 旧空格格式都能解析出 pid 与 busy。
    ② ★ 心跳超过 25 秒就算 stale —— 「停止」只杀 fresh 且 busy 的服务，
       否则 pid 被系统复用时会误杀无关进程（这是 taskkill 最危险的一种）。
    ③ 文件缺失 / 内容损坏一律 (0, False, False)，绝不猜。

不启动 worker：只把 worker.py 里的 _hb_state 源码抽出来，用临时目录当 RT。
"""
import io
import json
import os
import re
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "worker.py")


def load_hb_state(rt_dir):
    code = io.open(SRC, encoding="utf-8").read()
    start = code.index("def _hb_state(")
    end = code.index("def _kill_resident_server(")
    ns = {
        "os": os,
        "json": json,
        "time": time,
        "RT": rt_dir,
    }
    exec(compile(code[start:end], "<hb_state>", "exec"), ns)
    return ns["_hb_state"]


def write_hb(rt_dir, raw):
    p = os.path.join(rt_dir, "asr_hb.txt")
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(raw)
    return p


def main():
    fails = []
    tmp = tempfile.mkdtemp(prefix="asrsubs_hb_")
    hb_state = load_hb_state(tmp)

    def check(label, got, want):
        if got != want:
            fails.append("%s：期望 %r，实际 %r" % (label, want, got))

    now = int(time.time())

    # ① 正常 JSON：忙 / 闲
    write_hb(tmp, json.dumps({"t": now, "ready": 1, "model": "m", "pid": 4321, "busy": 1}))
    check("JSON 忙", hb_state(), (4321, True, True))
    write_hb(tmp, json.dumps({"t": now, "ready": 1, "model": "m", "pid": 4321, "busy": 0}))
    check("JSON 闲", hb_state(), (4321, False, True))

    # ② 过期心跳：pid 可能已被复用 → 不许 fresh
    write_hb(tmp, json.dumps({"t": now - 120, "ready": 1, "model": "m", "pid": 4321, "busy": 1}))
    check("JSON 过期", hb_state(), (4321, True, False))

    # ③ 旧空格格式（路径不含空格时可解析）
    write_hb(tmp, "%d 1 D:\\Models\\X 777 1" % now)
    check("旧格式 忙", hb_state(), (777, True, True))
    write_hb(tmp, "%d 0 D:\\Models\\X 888 0" % now)
    check("旧格式 闲", hb_state(), (888, False, True))
    write_hb(tmp, "%d 0 D:\\Models\\X 999 1" % (now - 300))
    check("旧格式 过期", hb_state(), (999, True, False))
    # 旧格式在模型路径为空时只剩 4 段：pid 与 busy 无法区分 → 不许猜
    write_hb(tmp, "%d 0  888 0" % now)
    check("旧格式 空模型路径", hb_state(), (0, False, False))

    # ④ 缺失 / 空 / 垃圾
    os.remove(os.path.join(tmp, "asr_hb.txt"))
    check("文件缺失", hb_state(), (0, False, False))
    write_hb(tmp, "")
    check("空文件", hb_state(), (0, False, False))
    write_hb(tmp, "{not json")
    check("坏 JSON", hb_state(), (0, False, False))
    write_hb(tmp, "abc def")
    check("垃圾文本", hb_state(), (0, False, False))

    # ⑤ 源码契约：停止路径必须看 fresh
    src = io.open(SRC, encoding="utf-8").read()
    if not re.search(r"if pid > 0 and busy and fresh:", src):
        fails.append("kill_all 的「停止」分支没有同时检查 busy 与 fresh")

    if fails:
        print("!!! 停止语义 %d 处不符合预期 !!!" % len(fails))
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS 停止语义：JSON/旧格式解析、过期不认、损坏不猜、停止只看 fresh+busy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
