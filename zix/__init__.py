# SPDX-FileCopyrightText: 2024-present machinelearningZH <datashop@statistik.zh.ch>
#
# SPDX-License-Identifier: MIT

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .understandability import get_cefr, get_zix

__all__ = ["get_cefr", "get_zix"]


def __getattr__(name: str) -> object:
    if name in __all__:
        # Training helpers must be importable before the fitted models exist.
        from .understandability import get_cefr, get_zix

        globals().update(get_cefr=get_cefr, get_zix=get_zix)
        return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
