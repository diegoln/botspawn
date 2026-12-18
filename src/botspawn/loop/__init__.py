"""The loop package: the design loop (`design`) and the generic search
(`search`, docs/design/02-legs.md, "The search").

`from botspawn.loop import run_design_loop` keeps working: the design
loop's names load on first use, so a module that imports `loop.search`
(the walker does) does not pull in the module library while it loads."""

from __future__ import annotations

import importlib
from typing import Any


def __getattr__(name: str) -> Any:
    if name.startswith("__"):
        raise AttributeError(name)
    design = importlib.import_module("botspawn.loop.design")
    try:
        return getattr(design, name)
    except AttributeError:
        raise AttributeError(f"module 'botspawn.loop' has no attribute {name!r}") from None
