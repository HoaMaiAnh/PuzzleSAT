"""Đọc các định dạng Nonogram dùng trong thực nghiệm N1 (chỉ dùng ở ``bench/``).

* ``.non`` (Steve Simpson, xuất từ webpbn với ``fmt=non``): đã có ``Nonogram.parse_non``; ở đây bổ sung
  kiểm tra số dòng/cột khớp ``width``/``height`` để phát hiện tệp hỏng.
* ``.g`` (Olšák, định dạng của bộ mẫu khảo sát của Jan Wolter): chỉ đọc câu đố đen trắng.
"""

from __future__ import annotations

import re

from puzzlesat.puzzles import Nonogram


class FormatError(ValueError):
    pass


def _header(text: str) -> dict[str, int]:
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*(width|height)\s+(\d+)", line)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def parse_non_checked(text: str) -> Nonogram:
    p = Nonogram.parse_non(text)
    hdr = _header(text)
    if hdr.get("height", p.h) != p.h or hdr.get("width", p.w) != p.w:
        raise FormatError(f"kích thước khai báo {hdr} khác số dòng gợi ý {p.h}x{p.w}")
    return p


def parse_olsak_g(text: str) -> Nonogram:
    """Đọc tệp ``.g`` đen trắng: mục ``: rows`` và ``: columns``, mỗi khối dạng ``3g`` hoặc ``3``."""
    rows: list[list[int]] = []
    cols: list[list[int]] = []
    target: list[list[int]] | None = None
    colors = set()
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith(":"):
            key = line[1:].strip().lower()
            target = rows if key.startswith("row") else cols if key.startswith("col") else None
            continue
        if target is None:
            m = re.match(r"([0-9a-z]):", line)
            if m and m.group(1) != "0":
                colors.add(m.group(1))
            continue
        if not line:
            target.append([])
            continue
        clue = []
        for tok in line.split():
            m = re.fullmatch(r"(\d+)([a-z]?)", tok)
            if not m:
                raise FormatError(f"khối không hợp lệ: {tok!r}")
            clue.append(int(m.group(1)))
        target.append(clue)
    if len(colors) > 1:
        raise FormatError("câu đố nhiều màu, không thuộc phạm vi (Nonogram đen trắng)")
    return Nonogram(rows, cols)
