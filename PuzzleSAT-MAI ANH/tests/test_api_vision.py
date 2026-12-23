"""Lớp dịch vụ (REST) và nhận dạng ảnh."""

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from puzzlesat import vision
from puzzlesat.puzzles import Sudoku

from .conftest import SUDOKU17


@pytest.fixture()
def client(tmp_path, monkeypatch):
    import service.app as appmod

    monkeypatch.setattr(appmod, "DB", tmp_path / "h.db")
    return TestClient(appmod.app)


def test_kinds_solve_compare_rate(client):
    ex = client.get("/api/kinds").json()["examples"]
    for p in ex.values():
        r = client.post("/api/solve", json={"puzzle": p}).json()
        assert r["status"] == "unique"
        assert client.post("/api/compare", json={"puzzle": p}).json()["rows"]
        assert client.post("/api/rate", json={"puzzle": p}).json()["level"] in (1, 2, 3, 4)
    multi = client.post("/api/solve", json={"puzzle": {"kind": "sudoku", "text": "." * 16}}).json()
    assert multi["status"] == "multiple" and multi["diff"]
    none = client.post("/api/solve", json={"puzzle": {"kind": "sudoku", "text": "11" + "." * 14}}).json()
    assert none["status"] == "none" and none["conflicts"]


def test_errors(client):
    assert client.post("/api/solve", json={"puzzle": {"kind": "sudoku", "text": "1"}}).status_code == 400
    assert client.post("/api/solve", json={"puzzle": {"kind": "x"}}).status_code == 400
    assert client.post("/api/solve", json={"puzzle": {"kind": "nonogram", "rows": [[1]], "cols": [[1]]},
                                           "solver": "dlx"}).status_code == 400
    assert client.post("/api/solve", json={"puzzle": "abc"}).status_code == 422
    assert client.post("/api/generate", json={"kind": "kakuro"}).status_code == 400
    assert client.post("/api/generate", json={"kind": "sudoku", "size": 16}).status_code == 400
    assert client.post("/api/generate", json={"kind": "sudoku", "level": 9}).status_code == 400
    assert client.post("/api/generate", json={"kind": "nonogram", "size": 40}).status_code == 400
    assert client.post("/api/generate", json={"kind": "starbattle", "size": 3}).status_code == 400
    assert client.post("/api/fewest", json={"grid": [[0] * 9] * 9}).status_code == 400
    assert client.post("/api/fewest", json={"grid": [[1, 2]]}).status_code == 400


def test_hint_flow(client):
    p = {"kind": "sudoku", "text": SUDOKU17[1]}
    sol = client.post("/api/solve", json={"puzzle": p}).json()["solutions"][0]
    h = client.post("/api/hint", json={"puzzle": p}).json()
    assert h["status"] == "ok" and h["reason"]
    r, c = h["cell"]
    if h["positive"]:
        assert sol[r][c] == h["value"]
    # ô điền sai
    empty = next((i, j) for i in range(9) for j in range(9) if Sudoku.parse(SUDOKU17[1]).grid[i][j] == 0)
    wrong_v = sol[empty[0]][empty[1]] % 9 + 1
    w = client.post("/api/hint", json={"puzzle": p, "entries": [[empty[0], empty[1], wrong_v]]}).json()
    assert w["status"] == "wrong" and w["wrong"] == [list(empty)]
    ok = client.post("/api/hint", json={"puzzle": p, "entries": [[empty[0], empty[1], sol[empty[0]][empty[1]]]]})
    assert ok.json()["status"] == "ok"
    bad = client.post("/api/hint", json={"puzzle": p, "entries": [[empty[0], empty[1], 12]]})
    assert bad.status_code in (200, 400)
    assert client.post("/api/hint", json={"puzzle": {"kind": "sudoku", "text": "." * 16}}).json()["status"] == "multiple"
    nono = client.get("/api/kinds").json()["examples"]["nonogram"]
    hn = client.post("/api/hint", json={"puzzle": nono, "entries": [[0, 0, 0]]}).json()
    assert hn["status"] in ("ok", "wrong") and (hn["status"] == "wrong" or hn["value"] in (0, 1))
    assert client.post("/api/hint", json={"puzzle": nono, "entries": [[9, 9, 1]]}).status_code == 400
    kak = client.get("/api/kinds").json()["examples"]["kakuro"]
    assert client.post("/api/hint", json={"puzzle": kak, "entries": [[1, 1, 7]]}).json()["status"] == "ok"
    assert client.post("/api/hint", json={"puzzle": kak, "entries": [[1, 1, 11]]}).status_code in (200, 400)


def test_generate_and_fewest(client):
    for body in ({"kind": "sudoku", "level": 1, "seed": 2}, {"kind": "sudoku", "size": 4, "seed": 1},
                 {"kind": "nonogram", "size": 6, "seed": 1}, {"kind": "starbattle", "size": 6, "seed": 1},
                 {"kind": "sudoku"}):
        r = client.post("/api/generate", json=body)
        assert r.status_code == 200, r.text
        assert r.json()["puzzle"]
    full = client.post("/api/solve", json={"puzzle": {"kind": "sudoku", "text": SUDOKU17[2]}}).json()["solutions"][0]
    f = client.post("/api/fewest", json={"grid": full, "time_limit": 2}).json()
    assert f["clues"] <= 26 and Sudoku(f["puzzle"]).clues == f["clues"]


def test_history_and_stats(client):
    for s in (30.0, 10.0):
        assert client.post("/api/history", json={"player": "an", "kind": "sudoku", "puzzle": "x", "seconds": s,
                                                 "level": 2}).json()["id"]
    assert client.post("/api/history", json={"player": "", "kind": "sudoku", "puzzle": "x",
                                             "seconds": 1}).status_code == 422
    items = client.get("/api/history", params={"player": "an"}).json()["items"]
    assert len(items) == 2
    g = client.get("/api/stats", params={"player": "an"}).json()["groups"][0]
    assert g["count"] == 2 and g["best_seconds"] == 10.0 and g["avg_seconds"] == 20.0


def test_static(client):
    assert "PuzzleSAT" in client.get("/").text
    assert client.get("/solver.js").status_code == 200


def test_recognize_endpoint_and_vision(client):
    grid = Sudoku.parse(SUDOKU17[5]).grid
    img = vision.synth_photo(grid, seed=3)
    ok, png = cv2.imencode(".png", img)
    r = client.post("/api/recognize", files={"image": ("a.png", png.tobytes(), "image/png")}, data={"size": "9"})
    assert r.status_code == 200 and r.json()["grid"] == grid
    bad = client.post("/api/recognize", files={"image": ("a.png", b"not an image", "image/png")})
    assert bad.status_code == 422
    blank = np.full((300, 300), 255, np.uint8)
    _, png2 = cv2.imencode(".png", blank)
    assert client.post("/api/recognize", files={"image": ("b.png", png2.tobytes(), "image/png")}).status_code == 422


@pytest.mark.parametrize("seed", range(8))
def test_vision_synthetic(seed):
    grid = Sudoku.parse(SUDOKU17[seed + 10]).grid
    rec = vision.recognize(vision.synth_photo(grid, seed=seed + 100))
    assert rec.grid == grid


def test_vision_helpers(tmp_path):
    assert vision.normalize_digit(np.zeros((10, 10), bool)).sum() == 0
    n = vision.train(tmp_path / "m.npz", per_font=1)
    assert n >= 9
    knn = vision.KNN.load(tmp_path / "m.npz")
    big = cv2.resize(vision.synth_photo(Sudoku.parse(SUDOKU17[0]).grid, seed=1), (1600, 1600))
    color = cv2.cvtColor(big, cv2.COLOR_GRAY2BGR)
    rec = vision.recognize(color, knn=knn)
    assert len(rec.grid) == 9
