from pathlib import Path

_sudoku17_path = Path(__file__).resolve().parent.parent / "data" / "sudoku17.txt"
SUDOKU17 = _sudoku17_path.read_text(encoding="utf-8").split()[:200] if _sudoku17_path.exists() else []
