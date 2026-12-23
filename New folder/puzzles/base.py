"""Giao diện chung cho các loại câu đố (T1).

Mỗi câu đố ``P`` có tập lời giải ``Sol(P)``. Phép mã hóa sinh công thức ``Φ_P`` trên các biến chính
(biến mô tả trực tiếp nội dung ô) và có thể thêm biến phụ. Hàm ``decode`` đọc lời giải từ một mô
hình; ``solution_literals`` cho hội ``σ`` các literal biến chính của một lời giải. Định lý T1 (báo
cáo, Chương 4): ``decode`` là song ánh từ tập mô hình của ``Φ_P`` chiếu lên biến chính tới
``Sol(P)``, với nghịch đảo là ``solution_literals``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Hashable
from dataclasses import dataclass, field
from typing import Any

from ..cnf import CNF


class PuzzleError(ValueError):
    """Dữ liệu câu đố sai định dạng."""


@dataclass
class Encoding:
    cnf: CNF
    primary: list[int] = field(default_factory=list)  # biến chính
    # với mỗi "ô" (khóa hiển thị), danh sách (giá trị, biến) - dùng cho gợi ý và giải thích
    cell_vars: dict[Any, list[tuple[Any, int]]] = field(default_factory=dict)


class Puzzle(ABC):
    kind: str = ""

    @abstractmethod
    def encode(self, amo: str = "pairwise") -> Encoding: ...

    @abstractmethod
    def decode(self, enc: Encoding, model: dict[int, bool]) -> Any: ...

    @abstractmethod
    def verify(self, solution: Any) -> bool:
        """Kiểm tra trực tiếp một lời giải theo luật chơi (độc lập với CNF)."""

    @abstractmethod
    def to_dict(self) -> dict[str, Any]: ...

    def solution_literals(self, enc: Encoding, solution: Any) -> list[int]:
        """Hội ``σ`` các literal biến chính mô tả ``solution``."""
        lits = []
        for cell, opts in enc.cell_vars.items():
            v = self.cell_value(solution, cell)
            for val, var in opts:
                lits.append(var if val == v else -var)
        return lits

    @abstractmethod
    def cell_value(self, solution: Any, cell: Hashable) -> Any: ...

    def explain_clause(self, enc: Encoding, clause: list[int], lit: int) -> str | None:
        """Tên quy tắc của người chơi tương ứng với mệnh đề đã ép ``lit`` (nếu nhận ra)."""
        return None

    def describe_literal(self, enc: Encoding, lit: int) -> str | None:
        """Mô tả literal bằng lời (dùng cho lý do gợi ý)."""
        name = enc.cnf.name_of(lit)
        if name is None:
            return None
        return f"{name} {'đúng' if lit > 0 else 'sai'}"


def as_int(x: Any, what: str) -> int:
    try:
        v = int(x)
    except (TypeError, ValueError) as e:
        raise PuzzleError(f"{what} phải là số nguyên") from e
    return v
