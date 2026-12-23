"""Tải Nonogram đen trắng từ webpbn.com cho thực nghiệm N1 (chạy trên máy của nhóm).

    python -m bench.fetch_webpbn --count 200            # duyệt mã 1, 2, 3, … tới khi đủ 200 câu hợp lệ
    python -m bench.fetch_webpbn --ids 1 6 16 21 ...    # hoặc chỉ định danh sách mã

Mỗi câu đố được ghi vào ``data/nonograms/webpbn-NNNNN.non`` (định dạng Steve Simpson) và một dòng
trong ``data/nonograms/MANIFEST.csv`` (mã, tiêu đề, tác giả, kích thước, ngày tải). Câu đố không tồn
tại, nhiều màu hoặc lỗi định dạng bị bỏ qua và ghi lý do. Giữa hai yêu cầu nghỉ ``--delay`` giây để không
gây tải cho máy chủ.

Bản quyền: câu đố trên webpbn thuộc về người đăng; trang cho phép tải về để dùng cá nhân nhưng không
cho phân phối lại. Vì vậy ``data/nonograms/`` nằm trong ``.gitignore``: chỉ đưa ``MANIFEST.csv`` (danh
sách mã) lên kho, người khác tự tải lại bằng ``--ids``.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import time
import urllib.parse
import urllib.request

from .common import DATA
from .nonofmt import FormatError, parse_non_checked

URL = "https://webpbn.com/export.cgi"
OUT = DATA / "nonograms"


def fetch(pid: int) -> str:
    body = urllib.parse.urlencode({"id": pid, "fmt": "non", "go": 1}).encode()
    req = urllib.request.Request(URL, data=body, headers={"User-Agent": "puzzlesat-bench/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return str(r.read().decode("utf-8", errors="replace"))


def meta(text: str, key: str) -> str:
    m = re.search(rf'^{key}\s+"(.*)"', text, re.M)
    return m.group(1) if m else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=200)
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--ids", type=int, nargs="*")
    ap.add_argument("--delay", type=float, default=1.0)
    ap.add_argument("--max-side", type=int, default=60, help="bỏ câu đố lớn hơn cạnh này")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = OUT / "MANIFEST.csv"
    new = not manifest.exists()
    ids = iter(a.ids) if a.ids else iter(range(a.start, 10**6))
    got = len(list(OUT.glob("webpbn-*.non")))
    with manifest.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["id", "title", "author", "width", "height", "downloaded"])
        for pid in ids:
            if got >= a.count:
                break
            path = OUT / f"webpbn-{pid:05d}.non"
            if path.exists():
                continue
            try:
                text = fetch(pid)
            except OSError as e:
                print(f"#{pid}: lỗi mạng {e}")
                time.sleep(a.delay)
                continue
            time.sleep(a.delay)
            if "rows" not in text or "columns" not in text:
                print(f"#{pid}: bỏ qua ({text.strip()[:60]!r})")
                continue
            try:
                p = parse_non_checked(text)
            except (FormatError, ValueError) as e:
                print(f"#{pid}: bỏ qua ({e})")
                continue
            if max(p.h, p.w) > a.max_side:
                print(f"#{pid}: bỏ qua (kích thước {p.h}x{p.w})")
                continue
            path.write_text(text, encoding="utf-8")
            w.writerow([pid, meta(text, "title"), meta(text, "by"), p.w, p.h, dt.date.today().isoformat()])
            fh.flush()
            got += 1
            print(f"#{pid}: {p.h}x{p.w} ({got}/{a.count})")


if __name__ == "__main__":
    main()
