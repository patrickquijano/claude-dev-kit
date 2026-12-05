"""Test helpers: load a script by repo-relative path (script dirs are not importable packages)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent


def load_script(relative_path: str) -> ModuleType:
    """Import `relative_path` (from the repo root) as a module named after its stem, cached in sys.modules."""
    path = ROOT / relative_path
    name = "cdk_script_" + relative_path.replace("/", "_").removesuffix(".py").replace("-", "_").replace(".", "_")
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {relative_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
