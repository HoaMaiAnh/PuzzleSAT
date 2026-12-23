"""Các loại câu đố được hỗ trợ (F1)."""

from __future__ import annotations

from typing import Any

from .puzzles.base import Encoding, Puzzle, PuzzleError
from .kakuro import Kakuro
from .nonogram import Nonogram
from .starbattle import StarBattle
from .sudoku import Sudoku

KINDS = {"sudoku": Sudoku, "nonogram": Nonogram, "starbattle": StarBattle, "kakuro": Kakuro}


def from_dict(data: dict[str, Any]) -> Puzzle:
    """Tạo câu đố từ JSON; ném ``PuzzleError`` nếu dữ liệu sai."""
    if not isinstance(data, dict):
        raise PuzzleError("dữ liệu câu đố phải là đối tượng JSON")
    kind = data.get("kind")
    try:
        if kind == "sudoku":
            if isinstance(data.get("text"), str):
                return Sudoku.parse(data["text"])
            return Sudoku(data["grid"])
        if kind == "nonogram":
            if isinstance(data.get("non"), str):
                return Nonogram.parse_non(data["non"])
            return Nonogram(data["rows"], data["cols"])
        if kind == "starbattle":
            return StarBattle(data["regions"], int(data.get("k", 1)))
        if kind == "kakuro":
            return Kakuro(data["grid"])
    except KeyError as e:
        raise PuzzleError(f"thiếu trường {e.args[0]!r}") from e
    except (TypeError, ValueError) as e:
        if isinstance(e, PuzzleError):
            raise
        raise PuzzleError(f"dữ liệu sai định dạng: {e}") from e
    raise PuzzleError(f"loại câu đố không hỗ trợ: {kind!r}")


__all__ = ["KINDS", "Encoding", "Kakuro", "Nonogram", "Puzzle", "PuzzleError", "StarBattle", "Sudoku", "from_dict"]
