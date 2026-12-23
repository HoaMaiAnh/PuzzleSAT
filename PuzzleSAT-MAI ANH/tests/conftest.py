from pathlib import Path

SUDOKU17 = (Path(__file__).resolve().parent.parent / "data" / "sudoku17.txt").read_text().split()[:200]
