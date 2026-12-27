"""Đăng ký, đăng nhập và quyền xem lịch sử."""

from fastapi.testclient import TestClient

from service import app as service


def test_auth_protects_history(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "DB", tmp_path / "a.db")
    c = TestClient(service.app)
    cred = {"name": "khoa_1", "password": "matkhau123"}
    token = c.post("/api/register", json=cred).json()["token"]
    assert c.post("/api/register", json=cred).status_code == 409
    assert c.post("/api/login", json={**cred, "password": "saimatkhau"}).status_code == 401
    assert c.post("/api/login", json=cred).status_code == 200
    q = {"player": "KHOA_1"}
    assert c.get("/api/history", params=q).status_code == 401
    assert c.get("/api/stats", params=q, headers={"X-Token": token}).status_code == 200
    c.post("/api/logout", headers={"X-Token": token})
    assert c.get("/api/history", params=q, headers={"X-Token": token}).status_code == 401


def test_leaderboard_counts_each_puzzle_once(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "DB", tmp_path / "b.db")
    c = TestClient(service.app)
    token = c.post("/api/register", json={"name": "lan_1", "password": "matkhau123"}).json()["token"]
    game = {"player": "lan_1", "kind": "sudoku", "seconds": 30,
            "puzzle": '{"kind":"sudoku","grid":[[1,0,3,0],[0,4,0,2],[2,0,4,0],[0,3,0,1]]}'}
    for _ in range(2):
        c.post("/api/history", json=game, headers={"X-Token": token})
    c.post("/api/history", json={**game, "player": "khach"})
    items = c.get("/api/leaderboard").json()["items"]
    assert items == [{"name": "lan_1", "points": 172, "games": 1, "high": 172}]


def test_admin_manages_users(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "DB", tmp_path / "c.db")
    monkeypatch.setenv("PUZZLESAT_ADMIN", "boss")
    c = TestClient(service.app)
    boss, user = (c.post("/api/register", json={"name": n, "password": "matkhau123"}).json()["token"] for n in ("boss", "user_1"))
    assert c.get("/api/admin/users", headers={"X-Token": user}).status_code == 403
    assert len(c.get("/api/admin/users", headers={"X-Token": boss}).json()["users"]) == 2
    assert c.delete("/api/admin/users/boss", headers={"X-Token": boss}).status_code == 400
    assert c.delete("/api/admin/users/user_1", headers={"X-Token": boss}).status_code == 200
    assert len(c.get("/api/admin/users", headers={"X-Token": boss}).json()["users"]) == 1
