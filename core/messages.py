"""Language-neutral messages.

The engine never writes sentences. It returns `msg("warn.unusual_rate", rate=7)`; the
i18n catalogs hold the wording for every language under the key "msg.<code>".
Adding or rewording a sentence therefore never breaks a translation lookup.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Msg:
    code: str
    params: tuple[tuple[str, Any], ...] = ()

    @property
    def args(self) -> dict[str, Any]:
        return dict(self.params)


def msg(code: str, **params: Any) -> Msg:
    return Msg(code, tuple(sorted(params.items())))
