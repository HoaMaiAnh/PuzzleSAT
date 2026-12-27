"""Lớp dịch vụ REST (R2) cho PuzzleSAT. Chạy: ``uvicorn service.app:app --port 8000``."""

from __future__ import annotations

import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from puzzlesat import native
from puzzlesat.generate import generate_nonogram, generate_starbattle, generate_sudoku
from puzzlesat.inference import LEVEL_NAMES, Reasoner, rate
from puzzlesat.minclues import fewest_clues
from puzzlesat.puzzles import Puzzle, PuzzleError, Sudoku, from_dict
from puzzlesat.solve import diff_cells, solve
from service import auth, ranking

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DB = Path(os.environ.get("PUZZLESAT_DB", ROOT / "puzzlesat.db"))

app = FastAPI(title="PuzzleSAT", version="1.0",
              description="Giải, kiểm tra duy nhất, gợi ý và sinh câu đố logic bằng quy dẫn về SAT")

EXAMPLES: dict[str, dict[str, Any]] = {
    "sudoku": {"kind": "sudoku",
               "text": "..9748...7.........2.1.9.....7...24..64.1.59..98...3.....8.3.2.........6...2759.."},
    "nonogram": {"kind": "nonogram",
                 "rows": [[2, 2], [7], [7], [5], [3], [1]],
                 "cols": [[2], [4], [5], [5], [5], [4], [2]]},
    "starbattle": {"kind": "starbattle", "k": 1,
                   "regions": ["AAAABB", "CCBBBB", "CCBBBB", "CCCDDB", "ECCDDD", "ECCFDD"]},
    "kakuro": {"kind": "kakuro", "grid": [["#", "8\\", "13\\", "#", "#"],
                                         ["\\15", ".", ".", "24\\", "#"],
                                         ["\\13", ".", ".", ".", "3\\"],
                                         ["#", "\\11", ".", ".", "."],
                                         ["#", "#", "\\9", ".", "."]]},
}


@app.exception_handler(PuzzleError)
async def puzzle_error(_: Request, exc: PuzzleError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


def _puzzle(data: dict[str, Any]) -> Puzzle:
    return from_dict(data)


# ------------------------------------------------------------------------- mô hình yêu cầu


class SolveReq(BaseModel):
    puzzle: dict[str, Any]
    solver: str = "auto"


class HintReq(BaseModel):
    puzzle: dict[str, Any]
    entries: list[list[int]] = Field(default_factory=list, description="[[hàng, cột, giá trị], …]")
    max_level: int = 3


class GenReq(BaseModel):
    kind: str = "sudoku"
    level: int | None = None
    size: int = 9
    seed: int | None = None


class FewestReq(BaseModel):
    grid: list[list[int]]
    time_limit: float = 20.0


class HistoryReq(BaseModel):
    player: str = Field(min_length=1, max_length=40)
    kind: str
    puzzle: str = Field(max_length=4000)
    seconds: float = Field(ge=0, le=86400)
    level: int | None = None
    hints: int = 0
    mistakes: int = Field(0, ge=0, le=10000)
    solved: bool = True
    correct: int | None = Field(None, ge=0, le=10000)


# ------------------------------------------------------------------------- API


@app.get("/api/kinds")
def kinds() -> dict[str, Any]:
    return {"kinds": list(EXAMPLES), "examples": EXAMPLES, "levels": LEVEL_NAMES,
            "native": native.available()}


def _solve_payload(p: Puzzle, solver: str) -> dict[str, Any]:
    try:
        rep = solve(p, solver)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    out: dict[str, Any] = {"status": rep.status, "solutions": rep.solutions, "solver": rep.solver,
                           "nodes": rep.nodes, "ms": round(rep.seconds * 1000, 3), "stats": rep.stats}
    if rep.status == "multiple":
        out["diff"] = diff_cells(rep.solutions[0], rep.solutions[1])
    if rep.status == "none" and isinstance(p, Sudoku):
        out["conflicts"] = p.conflicts()
    return out


@app.post("/api/solve")
def api_solve(req: SolveReq) -> dict[str, Any]:
    return _solve_payload(_puzzle(req.puzzle), req.solver)


@app.post("/api/compare")
def api_compare(req: SolveReq) -> dict[str, Any]:
    """So sánh số nút duyệt và thời gian của các bộ giải (T3)."""
    p = _puzzle(req.puzzle)
    solvers = ["dpll", "cdcl"]
    if isinstance(p, Sudoku):
        solvers += ["mrv", "dlx"] + (["mrv-c"] if p.size == 9 and native.available() else [])
    rows = []
    for s in solvers:
        rep = solve(p, s)
        rows.append({"solver": s, "status": rep.status, "nodes": rep.nodes, "ms": round(rep.seconds * 1000, 3)})
    return {"rows": rows}


def _assumption(p: Puzzle, enc: Any, r: int, c: int, v: int) -> int:
    opts = enc.cell_vars.get((r, c))
    if opts is None:
        raise HTTPException(400, f"ô ({r + 1}, {c + 1}) không nhập được")
    if p.kind in ("nonogram", "starbattle"):
        return int(opts[0][1]) if v else -int(opts[0][1])
    for val, var in opts:
        if val == v:
            return int(var)
    raise HTTPException(400, f"giá trị {v} không hợp lệ ở ô ({r + 1}, {c + 1})")


@app.post("/api/hint")
def api_hint(req: HintReq) -> dict[str, Any]:
    """F3: một bước gợi ý ở cấp suy luận thấp nhất, kèm lý do; báo ô điền sai nếu có."""
    p = _puzzle(req.puzzle)
    if any(len(e) != 3 for e in req.entries):
        raise HTTPException(400, "mỗi ô điền phải có dạng [hàng, cột, giá trị]")
    R = Reasoner(p)
    lits = [_assumption(p, R.enc, r, c, v) for r, c, v in req.entries]
    rep = solve(p)
    if rep.status != "unique":
        return {"status": rep.status, "message": "Câu đố không có lời giải duy nhất, không gợi ý theo suy luận."}
    sol = rep.solutions[0]
    wrong = [[r, c] for r, c, v in req.entries if p.cell_value(sol, (r, c)) != v]
    if wrong:
        return {"status": "wrong", "wrong": wrong, "message": f"Có {len(wrong)} ô điền sai."}
    R.start(lits)
    known = {x for x in lits if x > 0} | {x for x in R.solver.units if x > 0}
    step = R.next_step(known, max(1, min(3, req.max_level)))
    if step is None:
        return {"status": "none", "message": "Không tìm được bước suy luận ở các cấp 1–3; cần đoán và quay lui."}
    cell = list(step.cell) if isinstance(step.cell, tuple) else None
    value = step.value if step.literal > 0 else None
    if p.kind in ("nonogram", "starbattle"):
        value = 1 if step.literal > 0 else 0
    return {"status": "ok", "level": step.level, "level_name": LEVEL_NAMES[step.level], "cell": cell,
            "value": value, "positive": step.literal > 0, "text": step.text, "reason": step.reason}


@app.post("/api/rate")
def api_rate(req: SolveReq) -> dict[str, Any]:
    p = _puzzle(req.puzzle)
    r = rate(p)
    return {"level": r.level, "level_name": LEVEL_NAMES[r.level], "steps": r.steps_per_level}


@app.post("/api/generate")
def api_generate(req: GenReq) -> dict[str, Any]:
    seed = req.seed if req.seed is not None else int(time.time() * 1000) % 1_000_000
    if req.kind == "sudoku":
        if req.size not in (4, 9):
            raise HTTPException(400, "Sudoku sinh được cỡ 4 hoặc 9")
        if req.level is not None and not 1 <= req.level <= 4:
            raise HTTPException(400, "cấp độ 1–4")
        g = generate_sudoku(2 if req.size == 4 else 3, req.level, seed, tries=8)
    elif req.kind == "nonogram":
        if not 3 <= req.size <= 15:
            raise HTTPException(400, "Nonogram cỡ 3–15")
        g = generate_nonogram(req.size, req.size, seed=seed)
    elif req.kind == "starbattle":
        if not 5 <= req.size <= 10:
            raise HTTPException(400, "Star Battle cỡ 5–10")
        g = generate_starbattle(req.size, seed=seed)
    else:
        raise HTTPException(400, f"chưa hỗ trợ sinh loại {req.kind}")
    return {"puzzle": g.puzzle.to_dict(), "solution": g.solution, "level": g.level,
            "level_name": LEVEL_NAMES[g.level], "seed": seed, "attempts": g.attempts}


@app.post("/api/fewest")
def api_fewest(req: FewestReq) -> dict[str, Any]:
    """F5: từ lưới đầy đủ, tìm câu đố ít gợi ý nhất trong giới hạn thời gian (tối đa 60 s)."""
    try:
        full = Sudoku(req.grid)
    except PuzzleError as e:
        raise HTTPException(400, str(e)) from e
    if full.clues != full.size ** 2 or not full.verify(full.grid):
        raise HTTPException(400, "cần một lưới Sudoku đầy đủ và hợp lệ")
    r = fewest_clues(full.grid, max(1.0, min(60.0, req.time_limit)))
    return {"puzzle": r.puzzle, "clues": r.clues, "proved_minimum": r.exhausted,
            "history": r.history, "seconds": round(r.seconds, 2), "unavoidable_seeds": r.unavoidable}


@app.post("/api/recognize")
async def api_recognize(image: UploadFile = File(...), size: int = Form(9)) -> dict[str, Any]:
    from puzzlesat.vision import VisionError, recognize

    data = await image.read()
    if len(data) > 12 * 1024 * 1024:
        raise HTTPException(413, "ảnh quá lớn (tối đa 12 MB)")
    try:
        r = recognize(data, size)
    except VisionError as e:
        raise HTTPException(422, str(e)) from e
    return {"grid": r.grid, "confidence": r.confidence, "corners": r.corners}


# ------------------------------------------------------------------------- lịch sử (F6)


def _db() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)  # thư mục /data chưa có sẵn trên máy chủ
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY, player TEXT, kind TEXT, puzzle TEXT, seconds REAL,
        level INTEGER, hints INTEGER, solved INTEGER, at REAL)""")
    if "mistakes" not in [c[1] for c in con.execute("PRAGMA table_info(history)")]:
        con.execute("ALTER TABLE history ADD COLUMN mistakes INTEGER DEFAULT 0")
    if "correct" not in [c[1] for c in con.execute("PRAGMA table_info(history)")]:
        con.execute("ALTER TABLE history ADD COLUMN correct INTEGER")
    return con


class AuthReq(BaseModel):
    name: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(min_length=8, max_length=72)


@app.post("/api/register")
def api_register(req: AuthReq) -> dict[str, str]:
    with closing(_db()) as con, con:
        return auth.register(con, req.name, req.password)


@app.post("/api/login")
def api_login(req: AuthReq) -> dict[str, str]:
    with closing(_db()) as con, con:
        return auth.login(con, req.name, req.password)


@app.post("/api/logout")
def api_logout(x_token: str = Header("")) -> dict[str, bool]:
    with closing(_db()) as con, con:
        auth.logout(con, x_token)
    return {"ok": True}


@app.get("/api/admin/users")
def admin_users(x_token: str = Header("")) -> dict[str, Any]:
    with closing(_db()) as con, con:
        admin = auth.require_admin(con, x_token)
        return {"users": auth.list_users(con, admin)}


@app.delete("/api/admin/users/{name}")
def admin_delete(name: str, x_token: str = Header("")) -> dict[str, bool]:
    with closing(_db()) as con, con:
        if auth.require_admin(con, x_token).lower() == name.lower():
            raise HTTPException(400, "Không thể xoá tài khoản quản trị")
        auth.delete_user(con, name)
    return {"ok": True}


@app.get("/api/leaderboard")
def api_leaderboard(kind: str = "") -> dict[str, Any]:
    with closing(_db()) as con:
        return {"items": ranking.leaderboard(con, kind)}


@app.post("/api/history")
def add_history(req: HistoryReq, x_token: str = Header("")) -> dict[str, Any]:
    with closing(_db()) as con, con:
        player = auth.check_owner(con, req.player, x_token)
        if x_token and not auth.has_account(con, player):
            raise HTTPException(401, "Tài khoản không còn trên máy chủ. Hãy đăng xuất rồi đăng ký lại")
        cur = con.execute(
            "INSERT INTO history(player, kind, puzzle, seconds, level, hints, solved, at, mistakes, correct) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (player, req.kind, req.puzzle, req.seconds, req.level, req.hints, int(req.solved), time.time(), req.mistakes, req.correct))
        return {"id": cur.lastrowid}


@app.get("/api/history")
def get_history(player: str, limit: int = 50, x_token: str = Header("")) -> dict[str, Any]:
    with closing(_db()) as con:
        player = auth.check_owner(con, player, x_token)
        rows = con.execute(
            "SELECT id, kind, puzzle, seconds, level, hints, solved, at, mistakes, correct FROM history WHERE player=? "
            "ORDER BY at DESC LIMIT ?", (player, max(1, min(500, limit)))).fetchall()
        registered = auth.has_account(con, player)
    keys = ["id", "kind", "puzzle", "seconds", "level", "hints", "solved", "at", "mistakes", "correct"]
    items = [dict(zip(keys, r, strict=True)) for r in rows]
    for it in items:
        it["points"] = ranking.game_points(it["puzzle"], it["seconds"], it["hints"], it["mistakes"], it["solved"], it["correct"])
    return {"items": items, "registered": registered}


@app.get("/api/stats")
def get_stats(player: str, x_token: str = Header("")) -> dict[str, Any]:
    with closing(_db()) as con:
        player = auth.check_owner(con, player, x_token)
        rows = con.execute(
            "SELECT kind, level, COUNT(*), AVG(seconds), MIN(seconds), SUM(solved) FROM history "
            "WHERE player=? GROUP BY kind, level ORDER BY kind, level", (player,)).fetchall()
    return {"groups": [{"kind": k, "level": lv, "count": n, "avg_seconds": a, "best_seconds": b, "solved": s}
                       for k, lv, n, a, b, s in rows]}


# ------------------------------------------------------------------------- giao diện tĩnh


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


if WEB.exists():
    app.mount("/", StaticFiles(directory=WEB), name="web")
