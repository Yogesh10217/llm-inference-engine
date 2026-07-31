"""
Root conftest.py — loaded FIRST by pytest.
Ensures project root and SDK are on sys.path before any test module imports.
"""
import sys
import os

_ROOT = os.path.dirname(os.path.abspath(__file__))
_SDK = os.path.join(_ROOT, "sdk", "python")

for _p in (_ROOT, _SDK):
    if _p not in sys.path:
        sys.path.insert(0, _p)
