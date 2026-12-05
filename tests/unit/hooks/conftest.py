"""Puts `hooks/scripts/lib` on sys.path so the lib modules import each other by bare name, as the hook scripts do."""

import sys

from support import ROOT

LIB = str(ROOT / "hooks" / "scripts" / "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)
