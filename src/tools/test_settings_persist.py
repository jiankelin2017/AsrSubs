# -*- coding: utf-8 -*-
"""设置持久化：纠错表不得被空控件清空（2.0.5 回归）

要锁住的行为：
    ① 开窗回填没跑到（corrLoaded 为空）时，CurrentSettings 不能用控件的空串
       覆盖配置文件里已有的 corrections —— 改前正是这条链让「点一次开始生成
       就把纠错规则清空」。
    ② 回填确实跑过、用户主动清空时，空串是【有效值】，必须尊重（否则规则删不掉）。

不连 DaVinci：lupa 载入 AsrSubs.lua，控件用最小假对象。
"""
import io
import os
import re
import sys

import lupa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUA = os.path.join(ROOT, "AsrSubs.lua")


def load_app():
    src = io.open(LUA, encoding="utf-8").read()
    src = re.sub(r'if resolve == nil and type\(Resolve\) == "function" then'
                 r'[\s\S]*$', "", src)
    src += "\nreturn App\n"
    rt = lupa.LuaRuntime(unpack_returned_tuples=False)
    # ★ 别把测试日志写进安装目录的 AsrSubs_error.log
    rt.execute(r'''
do
  local real_open = io.open
  io.open = function(p, m)
    if type(p) == "string" and p:find("AsrSubs_error.log", 1, true) then
      return {write = function() end, close = function() end}
    end
    return real_open(p, m)
  end
end
''')
    return rt, rt.execute(src)


def main():
    rt, App = load_app()
    S = App.S

    corr = rt.table()
    corr["Text"] = ""
    corr["PlainText"] = ""
    items = rt.table()
    items["CorrEdit"] = corr
    S["items"] = items
    S["setItems"] = None
    S["uiSnap"] = rt.table()

    cfg = rt.table()
    cfg["lang"] = 0
    cfg["model"] = 0
    cfg["model_path"] = ""
    cfg["max_chars"] = 8
    cfg["all_punct"] = False
    cfg["end_punct"] = False
    cfg["split_pause"] = False
    cfg["corrections"] = "人参=人生,人叁\n重庆=崇庆"
    cfg["sidecar"] = True
    S["cfg"] = cfg

    # ① 没回填过 → 沿用配置里的旧值，不许写空
    S["corrLoaded"] = None
    t = App.CurrentSettings(App)
    got = t["corrections"]
    assert got == "人参=人生,人叁\n重庆=崇庆", "空控件把配置里的纠错表清空了：%r" % (got,)

    # ② 回填过 + 控件为空 = 用户主动清空 → 空串必须被保留
    S["corrLoaded"] = True
    t = App.CurrentSettings(App)
    assert t["corrections"] == "", "用户主动清空没有被尊重"

    print("ALL SETTINGS PERSIST TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
