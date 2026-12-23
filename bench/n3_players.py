"""N3 (người chơi): tương quan hạng Spearman giữa cấp độ khó dự đoán và thời gian giải.

Nguồn dữ liệu: bảng ``history`` trong SQLite của dịch vụ (``PUZZLESAT_DB``), do ứng dụng ghi khi người chơi
giải xong ở chế độ Chơi; hoặc tệp CSV cùng cột (``player,kind,puzzle,seconds,level,hints,solved``).

    python -m bench.n3_players --db puzzlesat.db
    python -m bench.n3_players --csv data/players/history.csv

Chỉ lấy lượt ``solved=1`` và ``hints=0`` (gợi ý làm sai lệch thời gian). Báo hai con số:
(1) ρ trên mọi lượt; (2) ρ trên thời gian đã chuẩn hóa theo từng người (chia cho trung vị của người đó),
để loại khác biệt tốc độ giữa người chơi. Khoảng tin cậy 95 % bằng bootstrap theo người chơi (hạt giống 2026).
"""

from __future__ import annotations

import argparse
import csv
import random
import sqlite3
import statistics
from pathlib import Path
from typing import Any

from .common import save


def ranks(xs: list[float]) -> list[float]:
    """Hạng trung bình (xử lý giá trị trùng)."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(x: list[float], y: list[float]) -> float:
    if len(x) < 3:
        return float("nan")
    rx, ry = ranks(x), ranks(y)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def load(db: Path | None, csv_path: Path | None) -> list[dict[str, Any]]:
    if csv_path:
        with csv_path.open(encoding="utf-8") as fh:
            return [dict(r) for r in csv.DictReader(fh)]
    assert db is not None
    con = sqlite3.connect(db)
    cur = con.execute("SELECT player, kind, puzzle, seconds, level, hints, solved FROM history")
    keys = ["player", "kind", "puzzle", "seconds", "level", "hints", "solved"]
    return [dict(zip(keys, r)) for r in cur.fetchall()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path)
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    if not a.db and not a.csv:
        ap.error("cần --db hoặc --csv")
    rows = [r for r in load(a.db, a.csv)
            if int(r["solved"] or 0) == 1 and int(r["hints"] or 0) == 0 and r["level"] not in (None, "")]
    players: dict[str, list[tuple[int, float]]] = {}
    for r in rows:
        players.setdefault(str(r["player"]), []).append((int(r["level"]), float(r["seconds"])))

    def both(ps: list[str]) -> tuple[float, float]:
        lv, sec, norm = [], [], []
        for p in ps:
            med = statistics.median(s for _, s in players[p])
            for lvl, s in players[p]:
                lv.append(float(lvl))
                sec.append(s)
                norm.append(s / med if med else s)
        return spearman(lv, sec), spearman(lv, norm)

    names = sorted(players)
    rho, rho_norm = both(names)
    rng = random.Random(2026)
    boots: list[float] = []
    for _ in range(a.boot if len(names) >= 2 else 0):
        rb = both([rng.choice(names) for _ in names])[1]
        if rb == rb:
            boots.append(rb)
    boots.sort()
    ci = (boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]) if boots else (float("nan"),) * 2
    by_level: dict[int, list[float]] = {}
    for p in names:
        for lvl, s in players[p]:
            by_level.setdefault(lvl, []).append(s)
    save("n3_players", {"players": len(names), "plays": len(rows), "spearman": rho,
                        "spearman_normalized": rho_norm, "ci95_normalized": list(ci),
                        "median_seconds_by_level": {k: statistics.median(v) for k, v in sorted(by_level.items())}})
    print(f"{len(names)} người chơi (yêu cầu ≥ 30), {len(rows)} lượt hợp lệ")
    print(f"Spearman ρ(cấp, thời gian) = {rho:.3f}; chuẩn hóa theo người = {rho_norm:.3f} "
          f"(KTC 95 %: {ci[0]:.3f} … {ci[1]:.3f})")


if __name__ == "__main__":
    main()
