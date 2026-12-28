"""Test helpers: load a script by repo-relative path (script dirs are not importable packages), read an eval case."""

from __future__ import annotations

import importlib.util
import re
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


def eval_case(skill_dir: str, case_id: str) -> str:
    """The table row or `id:` block of one case in `<skill_dir>/references/evals.md`, else an empty string."""
    name = re.escape(case_id)
    pattern = rf"^(?:\| {name} \|.*|id: {name}\n(?:.+\n)+)"
    text = (ROOT / skill_dir / "references" / "evals.md").read_text(encoding="utf-8")
    match = re.search(pattern, text, re.MULTILINE)
    return match.group(0) if match else ""
