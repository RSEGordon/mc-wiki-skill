"""工具 handler 的返回值包装 —— 全部插件共用这一份。

## 为什么需要它

Hermes 的工具 handler 只认**字符串**（或图片信封）。返回 dict 会被判成
tool_result_contract 错误，整条结果静默丢掉 —— 2026-10-31 群里的 mc_wiki
和 group_report 就是这么「没反应」的。

## 为什么要吃掉 kwargs

Hermes 调 handler 时不保证只传一个位置参数。实测会传这一组：

    task_id / session_id / tool_call_id / turn_id / api_request_id

老写法 ``def wrapper(args)`` 直接炸：

    TypeError: wrapper() got an unexpected keyword argument 'task_id'

而且失败是**整条工具调用失败**，群里看到的就是「插件报错」。

## 为什么只有这一份

这段代码原来被复制到七个插件的 ``__init__.py`` 里。2026-11-03 只修了撞见的那一个
（group-history），另外三个（group-report / group-diagram / mc-wiki）照样在崩 ——
复制粘贴的代码，修一份漏五份等于没修。

现在所有插件 ``from tool_result_text import as_text``，改一处全局生效。
"""
from __future__ import annotations

import json
from functools import wraps
from typing import Any, Callable


def as_text(fn: Callable[..., Any]) -> Callable[..., str]:
    """把返回 dict/list 的工具函数包成 Hermes 能吃的 JSON 字符串。

    字符串原样返回；任何异常也转成 JSON 而不是往外抛 —— 抛出去就是整条工具
    调用失败，模型那边看到的是「工具执行失败」，拿不到任何有用信息。
    """

    @wraps(fn)
    def wrapper(args: Any = None, **kwargs: Any) -> str:
        try:
            result = fn(args, **kwargs)
        except Exception as exc:  # noqa: BLE001
            return json.dumps(
                {"success": False, "error": f"{type(exc).__name__}: {exc}"},
                ensure_ascii=False,
            )
        if isinstance(result, str):
            return result
        return json.dumps(result, ensure_ascii=False, default=str)

    return wrapper


__all__ = ["as_text"]
