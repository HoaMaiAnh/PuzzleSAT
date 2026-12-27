"""Điểm và bảng xếp hạng. Độ khó do máy chủ tự chấm; mỗi đề chỉ tính lần tốt nhất của một người."""

from __future__ import annotations

import json
import sqlite3
from functools import lru_cache
from typing import Any

from puzzlesat.inference import rate
from puzzlesat.puzzles import from_dict
from service import auth


@lru_cache(maxsize=2048)
def _rating(puzzle: str) -> tuple[int, int] | None:
    """(cấp, số ô) của đề; None nếu dữ liệu không đọc được."""
    try:
        data = json.loads(puzzle)
        level = rate(from_dict(data)).level
        if data["kind"] == "nonogram":
            return level, len(data["rows"]) * len(data["cols"])
        return level, len(data.get("grid") or data["regions"]) ** 2
    except Exception:  # bản ghi hỏng không được làm sập bảng xếp hạng
        return None


def score(level: int, cells: int, seconds: float, hints: int) -> int:
    """cấp × số ô, thưởng tối đa gấp đôi nếu xong nhanh (dưới 5 phút), trừ 20 điểm mỗi gợi ý."""
    base = level * cells
    return max(1, round(base * (1 + max(0.0, 300 - seconds) / 300)) - 20 * hints)


def leaderboard(con: sqlite3.Connection, kind: str, limit: int = 10) -> list[dict[str, Any]]:
    auth._tables(con)
    sql = ("SELECT u.name, h.puzzle, h.seconds, h.hints FROM history h JOIN users u ON u.name=h.player "
           "WHERE h.solved=1 AND (?='' OR h.kind=?)")
    best: dict[tuple[str, str], int] = {}
    for name, puzzle, seconds, hints in con.execute(sql, (kind, kind)):
        r = _rating(puzzle)
        if r is not None:
            key = (name, puzzle)
            best[key] = max(best.get(key, 0), score(*r, seconds, max(0, hints)))
    total: dict[str, list[int]] = {}
    for (name, _), points in best.items():
        t = total.setdefault(name, [0, 0, 0])
        t[0] += points
        t[1] += 1
        t[2] = max(t[2], points)
    top = sorted(total.items(), key=lambda kv: (-kv[1][0], kv[0]))[:limit]
    return [{"name": n, "points": p, "games": g, "high": h} for n, (p, g, h) in top]
