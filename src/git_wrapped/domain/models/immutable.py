import builtins
from collections.abc import Mapping
from typing import Any

_frozendict: Any = getattr(builtins, "frozendict")


def freeze_mapping[Key, Value](
    mapping: Mapping[Key, Value],
) -> Mapping[Key, Value]:
    return _frozendict(mapping)
