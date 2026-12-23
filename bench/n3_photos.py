"""N3 (ảnh): đo độ chính xác nhận dạng lưới Sudoku trên ảnh tự chụp.

Chuẩn bị (xem ``docs/nop_bai/n3_giao_thuc.md``):

* ``data/photos/*.jpg`` (hoặc .png): ảnh chụp bằng điện thoại, mỗi ảnh một đề;
* ``data/photos/labels.csv`` với cột ``file,size,puzzle,device,lighting,angle``; ``puzzle`` là chuỗi
  ``size*size`` ký tự, ``0`` hoặc ``.`` cho ô trống (đáp án đúng do người nhập tay và kiểm tra chéo).

    python -m bench.n3_photos                  # ghi results/n3_photos.json
    python -m bench.n3_photos --dir THƯ_MỤC

Một ảnh được tính đúng khi **toàn bộ** lưới khớp nhãn (tiêu chí N3: ≥ 95 % của 200 ảnh).
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any

from puzzlesat.vision import VisionError, recognize

from .common import DATA, save


def as_grid(s: str, size: int) -> list[list[int]]:
    s = s.strip().replace(".", "0")
    if len(s) != size * size:
        raise ValueError(f"nhãn dài {len(s)} ký tự, cần {size * size}")
    vals = [int(ch, 36) for ch in s]
    return [vals[r * size:(r + 1) * size] for r in range(size)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=DATA / "photos")
    a = ap.parse_args()
    rows: list[dict[str, Any]] = []
    with (a.dir / "labels.csv").open(encoding="utf-8") as fh:
        for rec in csv.DictReader(fh):
            size = int(rec.get("size") or 9)
            truth = as_grid(rec["puzzle"], size)
            item: dict[str, Any] = {k: rec.get(k, "") for k in ("file", "device", "lighting", "angle")}
            try:
                got = recognize((a.dir / rec["file"]).read_bytes(), size=size).grid
                wrong = sum(1 for r in range(size) for c in range(size) if got[r][c] != truth[r][c])
                item.update(found_grid=True, wrong_cells=wrong, correct=wrong == 0)
            except (VisionError, OSError) as e:
                item.update(found_grid=False, wrong_cells=size * size, correct=False, error=str(e))
            rows.append(item)
            print(f"{item['file']:30s} {'ĐÚNG' if item['correct'] else 'sai'} ({item['wrong_cells']} ô sai)")
    n = len(rows)
    ok = sum(1 for x in rows if x["correct"])
    cells = sum(x["wrong_cells"] for x in rows)
    by: dict[str, dict[str, int]] = {}
    for key in ("device", "lighting", "angle"):
        for x in rows:
            g = by.setdefault(f"{key}={x[key]}", {"n": 0, "correct": 0})
            g["n"] += 1
            g["correct"] += int(x["correct"])
    save("n3_photos", {"count": n, "correct": ok, "rate": ok / n if n else 0.0,
                       "wrong_cells_total": cells, "groups": by, "items": rows})
    print(f"Nhận dạng đúng toàn bộ lưới: {ok}/{n} = {100 * ok / max(n, 1):.1f} % (yêu cầu ≥ 95 %)")


if __name__ == "__main__":
    main()
