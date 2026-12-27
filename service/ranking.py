"""Điểm và bảng xếp hạng. Độ khó do máy chủ tự chấm; mỗi đề chỉ tính lần tốt nhất của một người."""

from __future__ import annotations

import json
import sqlite3
from functools import lru_cache
from typing import Any

from puzzlesat.inference import rate
from puzzlesat.puzzles import from_dict
from service import auth


# (điểm mỗi ô đúng, điểm trừ mỗi lần sai) – phải khớp web/app.js
POINTS = {"sudoku": (10, 5), "kakuro": (15, 5), "nonogram": (5, 5), "starbattle": (30, 10)}


@lru_cache(maxsize=2048)
def _rating(puzzle: str) -> tuple[str, int, int] | None:
    """(loại, cấp, số ô cần điền đúng); None nếu dữ liệu không đọc được."""
    try:
        data = json.loads(puzzle)
        level = rate(from_dict(data)).level
        kind = data["kind"]
        if kind == "nonogram":
            cells = sum(sum(row) for row in data["rows"])
        elif kind == "starbattle":
            cells = len(data["regions"]) * data.get("k", 1)
        else:
            empty = "." if kind == "kakuro" else 0
            cells = sum(row.count(empty) for row in data["grid"])
        return kind, level, cells
    except Exception:  # bản ghi hỏng không được làm sập bảng xếp hạng
        return None


def score(kind: str, level: int, cells: int, seconds: float, hints: int, mistakes: int = 0) -> int:
    """Điểm ô đúng + thưởng nhanh (dưới 5 phút) + thưởng cấp, trừ lỗi và gợi ý."""
    plus, minus = POINTS[kind]
    base = cells * plus
    bonus = int(base * max(0.0, 300 - seconds) / 300 + 0.5) + 20 * level
    return max(1, base + bonus - minus * mistakes - 20 * hints)


def leaderboard(con: sqlite3.Connection, kind: str, limit: int = 10) -> list[dict[str, Any]]:
    auth._tables(con)
    sql = ("SELECT u.name, h.puzzle, h.seconds, h.hints, h.mistakes, h.solved, h.correct FROM history h JOIN users u ON u.name=h.player "
           "WHERE (h.solved=1 OR h.correct>0) AND (?='' OR h.kind=?)")
    best: dict[tuple[str, str], int] = {}
    for name, puzzle, seconds, hints, mistakes, solved, correct in con.execute(sql, (kind, kind)):
        r = _rating(puzzle)
        if r is not None:
            key = (name, puzzle)
            if solved:
                points = score(*r, seconds, max(0, hints), mistakes or 0)
            else:  # nộp dở: chỉ tính ô đúng, không thưởng
                plus, minus = POINTS[r[0]]
                points = max(0, min(correct, r[2]) * plus - minus * (mistakes or 0) - 20 * max(0, hints))
            best[key] = max(best.get(key, 0), points)
    total: dict[str, list[int]] = {}
    for (name, _), points in best.items():
        t = total.setdefault(name, [0, 0, 0])
        t[0] += points
        t[1] += 1
        t[2] = max(t[2], points)
    top = sorted(total.items(), key=lambda kv: (-kv[1][0], kv[0]))[:limit]
    return [{"name": n, "points": p, "games": g, "high": h} for n, (p, g, h) in top]
