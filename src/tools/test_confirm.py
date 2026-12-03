# -*- coding: utf-8 -*-
"""确认框（2.0.5 回归）

真机结论（日志实证）：`UIManager` 上**没有 MessageBox 方法** ——
`attempt to call method 'MessageBox' (a nil value)`。
所以 2.0.5 第一版做的「6 秒内再点一次」二次确认，在本机等于每次删除都要点两下，
用户反馈"多余且无用"，已移除。

现在要锁住的行为：
    ① 用 App.S.ui 调 MessageBox（不是那个只在 OnRun 里存在的全局 ui）。
    ② 有明确答复时按答复走：true/"OK" 确定；false/0/"Cancel"/"No" 取消。
    ③ MessageBox 不存在 / 抛错 / 返回 nil → 直接执行（不拦、不二次点击），
       只把"本次会话确认框不可用"记一次日志。
    ④ 删除/粗剪的兜底是 Ctrl+Z / 撤销栈，不是重复点击。

不连 DaVinci：lupa 载入 AsrSubs.lua（摘掉入口块），ui 用假对象。
"""
import io
import os
import re
import sys

import lupa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUA = os.path.join(ROOT, "AsrSubs.lua")


class FakeUI:
    """ret 为返回值；exc 为要抛出的异常（模拟 MessageBox 不存在）。"""

    def __init__(self, ret=None, exc=None):
        self.ret = ret
        self.exc = exc

    def MessageBox(self, *args):
        if self.exc is not None:
            raise self.exc
        return self.ret


def load_app(rt=None):
    if rt is None:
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
    src = io.open(LUA, encoding="utf-8").read()
    src = re.sub(r'if resolve == nil and type\(Resolve\) == "function" then'
                 r'[\s\S]*$', "", src)
    src += "\nreturn App\n"
    return rt, rt.execute(src)


def ask(App):
    return App.Confirm(App, "确认？")


def main():
    rt, App = load_app()
    S = App.S

    # ① 没有 ui 上下文 → 不拦
    S["ui"] = None
    assert ask(App) is True, "无 ui 时应直接执行"

    # ② MessageBox 不存在（抛错）→ 不拦，且只记一次日志
    S["ui"] = FakeUI(exc=RuntimeError("attempt to call method 'MessageBox' (a nil value)"))
    S["confirmUnavailable"] = None
    assert ask(App) is True, "MessageBox 不存在时应直接执行"
    assert ask(App) is True, "第二次同样直接执行"
    assert S["confirmUnavailable"] is True, "应记下本次会话确认框不可用"

    # ③ 有明确答复
    for ret in (True, "OK", "Ok"):
        S["ui"] = FakeUI(ret=ret)
        assert ask(App) is True, "返回 %r 应视为确定" % (ret,)
    for ret in (False, 0, "Cancel", "cancel", "No"):
        S["ui"] = FakeUI(ret=ret)
        assert ask(App) is False, "返回 %r 应视为取消" % (ret,)

    # ④ 有方法但没给答复（nil）→ 不拦（不再要求点第二次）
    S["ui"] = FakeUI(ret=None)
    assert ask(App) is True, "返回 nil 时应直接执行，不搞二次点击"

    # ⑤ 源码契约：不许再出现「再点一次」/ armedAt 那套
    src = io.open(LUA, encoding="utf-8").read()
    if "armedAt" in src:
        print("!!! 仍然存在 armedAt 二次确认逻辑")
        return 1
    if "再点一次确认" in src:
        print("!!! 仍然存在「再点一次确认」文案")
        return 1

    print("ALL CONFIRM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
