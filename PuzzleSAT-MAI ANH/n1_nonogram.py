"""N1 (Nonogram): giải ≥ 200 Nonogram bằng CDCL tự cài, đối chứng MiniSat (PySAT), kiểm tra duy nhất.

Nguồn dữ liệu, theo thứ tự ưu tiên:

* ``--dir THƯ_MỤC`` hoặc ``data/nonograms/``: các tệp ``.non`` (tải bằng ``python -m bench.fetch_webpbn``)
  và ``.g`` (bộ mẫu khảo sát của Jan Wolter, định dạng Olšák);
* nếu không có tệp nào: 200 Nonogram tổng hợp sinh từ ảnh ngẫu nhiên, hạt giống 2026.

Mỗi câu đố chạy CDCL trong một tiến trình con với giới hạn ``--timeout`` giây (mặc định 100 s).

    python -m bench.n1_nonogram                       # data/nonograms/ hoặc tổng hợp
    python -m bench.n1_nonogram --dir /đường/dẫn --name n1_nonogram_survey --timeout 100
"""

from __future__ import annotations

import argparse
import multiprocessing as mp
import random
import time
from pathlib import Path
from typing import Any

from pysat.solvers import Minisat22

from puzzlesat.cdcl import CDCL
from puzzlesat.puzzles import Nonogram

from .common import DATA, save, summary
from .nonofmt import FormatError, parse_non_checked, parse_olsak_g


def load(folder: Path) -> tuple[str, list[tuple[str, Nonogram]]]:
    files = sorted([*folder.glob("*.non"), *folder.glob("*.g")]) if folder.exists() else []
    if files:
        out = []
        for f in files:
            text = f.read_text(encoding="utf-8", errors="replace")
            try:
                out.append((f.stem, parse_non_checked(text) if f.suffix == ".non" else parse_olsak_g(text)))
            except (FormatError, ValueError) as e:
                print(f"bỏ qua {f.name}: {e}")
        return str(folder), out
    rng = random.Random(2026)
    synth = []
    for i in range(200):
        h = rng.choice([10, 15, 20, 25])
        w = rng.choice([10, 15, 20, 25])
        dens = rng.uniform(0.45, 0.7)
        img = [[1 if rng.random() < dens else 0 for _ in range(w)] for _ in range(h)]
        synth.append((f"synth-{i:03d}-{h}x{w}", Nonogram.from_image(img)))
    return "synthetic", synth


def _cdcl_worker(p: Nonogram, q: Any) -> None:
    enc = p.encode()
    t = time.perf_counter()
    r = CDCL(enc.cnf.num_vars, enc.cnf.clauses).solve()
    ms = (time.perf_counter() - t) * 1000
    ok = r.sat and p.verify(p.decode(enc, r.model))
    q.put((r.sat, ok, ms, r.stats.decisions, r.stats.conflicts))


def _in_subprocess(target: Any, p: Nonogram, timeout: float) -> Any:
    """Chạy ``target(p, queue)`` trong tiến trình con; trả ``None`` nếu quá ``timeout`` giây."""
    q: Any = mp.Queue()
    proc = mp.Process(target=target, args=(p, q))
    proc.start()
    proc.join(timeout)
    if proc.is_alive():
        proc.terminate()
        proc.join()
        return None
    return q.get()


def run_cdcl(p: Nonogram, timeout: float) -> tuple[bool | None, bool, float | None, int, int]:
    res = _in_subprocess(_cdcl_worker, p, timeout)
    return res if res is not None else (None, False, None, 0, 0)


def _ref_worker(p: Nonogram, q: Any) -> None:
    q.put(reference(p))


def reference(p: Nonogram) -> tuple[bool, bool | None, float]:
    """MiniSat: (thỏa?, duy nhất?, thời gian giải ms)."""
    enc = p.encode()
    with Minisat22(bootstrap_with=enc.cnf.clauses) as s:
        t = time.perf_counter()
        sat = s.solve()
        ms = (time.perf_counter() - t) * 1000
        if not sat:
            return False, False, ms
        model = {abs(v): v > 0 for v in s.get_model()}
        sol = p.decode(enc, model)
        s.add_clause([-lit for lit in p.solution_literals(enc, sol)])
        unique = not s.solve()
    return True, unique, ms


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=DATA / "nonograms")
    ap.add_argument("--name", default="n1_nonogram")
    ap.add_argument("--timeout", type=float, default=100.0)
    a = ap.parse_args()
    source, items = load(a.dir)
    rows: list[dict[str, Any]] = []
    ours, ref = [], []
    for name, p in items:
        enc = p.encode()
        rres = _in_subprocess(_ref_worker, p, a.timeout)
        rsat, runique, rms = rres if rres is not None else (None, None, float("nan"))
        sat, ok, ms, dec, conf = run_cdcl(p, a.timeout)
        if sat is not None:
            if rsat is not None:
                assert sat == rsat, f"{name}: CDCL và MiniSat không khớp"
            ours.append(ms or 0.0)
        if rres is not None:
            ref.append(rms)
        rows.append({"name": name, "h": p.h, "w": p.w, "vars": enc.cnf.num_vars, "clauses": len(enc.cnf.clauses),
                     "solved": ok, "timeout": sat is None, "ms": ms, "pysat_ms": rms, "unique": runique,
                     "decisions": dec, "conflicts": conf})
        shown = f"{ms:9.1f}" if ms is not None else "    -    "
        print(f"{name:22s} {p.h:3d}x{p.w:<3d} {'đúng' if ok else ('quá giờ' if sat is None else 'SAI')} "
              f"CDCL {shown} ms  MiniSat {rms:8.1f} ms  {'?' if runique is None else 'duy nhất' if runique else 'nhiều nghiệm'}", flush=True)
    solved = sum(1 for x in rows if x["solved"])
    both = [(x["ms"], x["pysat_ms"]) for x in rows if x["solved"] and x["pysat_ms"] == x["pysat_ms"]]
    save(a.name, {"source": source, "count": len(rows), "solved": solved, "timeout_s": a.timeout,
                  "unique": sum(1 for x in rows if x["unique"]), "cdcl_ms": summary(ours),
                  "pysat_solve_ms": summary(ref),
                  "median_ratio_cdcl_over_pysat": summary([o / max(r, 1e-3) for o, r in both]).get("median"),
                  "items": rows})
    print(f"nguồn {source}: giải đúng {solved}/{len(rows)} trong {a.timeout:g} s; "
          f"duy nhất {sum(1 for x in rows if x['unique'])}/{len(rows)}")


if __name__ == "__main__":
    main()
