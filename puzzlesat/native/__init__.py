"""Nạp thư viện C (``sudoku_native.c``) qua ctypes; tự biên dịch lần đầu nếu có trình biên dịch.

Nếu không biên dịch được (không có ``cc``), ``available()`` trả về False và mọi nơi gọi dùng bản
Python tương đương. Biến môi trường ``PUZZLESAT_NO_NATIVE=1`` buộc dùng bản Python.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

_SRC = Path(__file__).with_name("sudoku_native.c")
_lib: ctypes.CDLL | None = None
_tried = False


def _build() -> ctypes.CDLL | None:
    if os.environ.get("PUZZLESAT_NO_NATIVE") == "1":
        return None
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    src = _SRC.read_bytes()
    tag = hashlib.sha1(src).hexdigest()[:12]
    cache = Path(os.environ.get("PUZZLESAT_CACHE", Path(tempfile.gettempdir()) / "puzzlesat-native"))
    so = cache / f"libsudoku_native_{tag}.so"
    if not so.exists():
        if cc is None:
            return None
        cache.mkdir(parents=True, exist_ok=True)
        tmp = so.with_suffix(f".{os.getpid()}.tmp")
        r = subprocess.run([cc, "-O2", "-shared", "-fPIC", "-o", str(tmp), str(_SRC)],
                           capture_output=True, text=True)
        if r.returncode != 0:  # pragma: no cover - phụ thuộc môi trường
            return None
        os.replace(tmp, so)
    lib = ctypes.CDLL(str(so))
    lib.sudoku_solve.restype = ctypes.c_int
    lib.sudoku_solve.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.POINTER(ctypes.c_long)]
    lib.hitting_search.restype = ctypes.c_int
    lib.hitting_search.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(ctypes.c_uint64), ctypes.c_int,
                                   ctypes.c_double, ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_long)]
    return lib


def lib() -> ctypes.CDLL | None:
    global _lib, _tried
    if not _tried:
        _tried = True
        _lib = _build()
    return _lib


def available() -> bool:
    return lib() is not None


def solve9(grid: list[list[int]], limit: int = 2) -> tuple[list[list[list[int]]], int]:
    """Giải Sudoku 9×9 bằng C. Trả về (lời giải, số nút)."""
    L = lib()
    assert L is not None
    buf = bytes(v for row in grid for v in row)
    out = ctypes.create_string_buffer(162)
    nodes = ctypes.c_long(0)
    f = L.sudoku_solve(buf, limit, out, ctypes.byref(nodes))
    sols = []
    raw = out.raw
    for t in range(max(0, min(f, 2))):
        sols.append([list(raw[81 * t + 9 * r: 81 * t + 9 * r + 9]) for r in range(9)])
    return sols, nodes.value


def hitting_search(grid: list[list[int]], k: int, sets: list[int], time_limit: float) -> tuple[int, int, list[int]]:
    """Trả về (mã kết quả 1/0/-1, mặt nạ gợi ý, [số nút, số lần kiểm tra, số tập])."""
    L = lib()
    assert L is not None
    arr = (ctypes.c_uint64 * (2 * max(1, len(sets))))()
    for t, s in enumerate(sets):
        arr[2 * t] = s & ((1 << 64) - 1)
        arr[2 * t + 1] = s >> 64
    out = (ctypes.c_uint64 * 2)()
    stats = (ctypes.c_long * 3)()
    buf = bytes(v for row in grid for v in row)
    ret = L.hitting_search(buf, k, arr, len(sets), time_limit, out, stats)
    return ret, int(out[0]) | (int(out[1]) << 64), list(stats)
