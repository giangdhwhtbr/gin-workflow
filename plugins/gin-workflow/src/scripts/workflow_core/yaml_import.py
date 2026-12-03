"""The YAML module: the system PyYAML when it imports, else the copy vendored under scripts/_vendor."""

from __future__ import annotations

import types


def module() -> types.ModuleType:
    try:
        import yaml
    except ImportError:
        from _vendor import yaml
    return yaml
