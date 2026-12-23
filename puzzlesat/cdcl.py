"""Bộ giải CDCL (conflict-driven clause learning) – phần mở rộng của DPLL (T3) dùng cho Nonogram lớn.

Khác DPLL ở ``sat.py``: khi xung đột, phân tích đồ thị suy diễn theo lược đồ 1UIP để học một mệnh
đề mới (hệ quả hợp giải của các mệnh đề cũ), quay lui không theo thứ tự thời gian tới mức quyết
định thứ hai lớn nhất trong mệnh đề học được; chọn biến theo VSIDS (điểm hoạt động tăng ở biến tham
gia xung đột, suy giảm theo cấp số nhân); lưu pha; khởi động lại theo dãy Luby.

Tính đúng: mệnh đề học được là hệ quả logic của công thức (thu được bằng chuỗi hợp giải), nên thêm
nó không đổi tập mô hình; khi xung đột ở mức 0, công thức không thỏa được.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable, Sequence

from .sat import SatResult, SatStats


def luby(i: int) -> int:
    """Phần tử thứ ``i`` (từ 1) của dãy Luby 1,1,2,1,1,2,4,…"""
    k = 1
    while (1 << k) - 1 < i:
        k += 1
    while (1 << k) - 1 != i:
        i -= (1 << (k - 1)) - 1
        k = 1
        while (1 << k) - 1 < i:
            k += 1
    return 1 << (k - 1)


class CDCL:
    def __init__(self, num_vars: int, clauses: Iterable[Sequence[int]]) -> None:
        n = num_vars
        self.n = n
        self.val = [0] * (n + 1)
        self.level = [0] * (n + 1)
        self.reason = [-1] * (n + 1)
        self.phase = [-1] * (n + 1)
        self.activity = [0.0] * (n + 1)
        self.inc = 1.0
        self.clauses: list[list[int]] = []
        self.watches: dict[int, list[int]] = {}
        self.trail: list[int] = []
        self.trail_lim: list[int] = []
        self.qhead = 0
        self.ok = True
        self.stats = SatStats()
        units = []
        for c in clauses:
            cl = list(dict.fromkeys(c))
            if any(-x in cl for x in cl):
                continue
            for x in cl:
                if abs(x) > n:
                    raise ValueError(f"biến {abs(x)} vượt quá {n}")
                self.activity[abs(x)] += 1.0 / max(1, len(cl))
            if not cl:
                self.ok = False
            elif len(cl) == 1:
                units.append(cl[0])
            else:
                self._attach(cl)
        self.heap = [(-self.activity[v], v) for v in range(1, n + 1)]
        heapq.heapify(self.heap)
        for u in units:
            if self._value(u) == -1:
                self.ok = False
            elif self._value(u) == 0:
                self._enqueue(u, -1)

    def _attach(self, cl: list[int]) -> int:
        idx = len(self.clauses)
        self.clauses.append(cl)
        self.watches.setdefault(cl[0], []).append(idx)
        self.watches.setdefault(cl[1], []).append(idx)
        return idx

    def _value(self, lit: int) -> int:
        v = self.val[abs(lit)]
        return v if lit > 0 else -v

    def _enqueue(self, lit: int, reason: int) -> None:
        v = abs(lit)
        self.val[v] = 1 if lit > 0 else -1
        self.level[v] = len(self.trail_lim)
        self.reason[v] = reason
        self.trail.append(lit)

    def _propagate(self) -> int:
        """Lan truyền đơn vị; trả về chỉ số mệnh đề xung đột hoặc -1."""
        val, clauses, watches = self.val, self.clauses, self.watches
        while self.qhead < len(self.trail):
            false_lit = -self.trail[self.qhead]
            self.qhead += 1
            wl = watches.get(false_lit)
            if not wl:
                continue
            j = 0
            while j < len(wl):
                ci = wl[j]
                c = clauses[ci]
                if c[0] == false_lit:
                    c[0], c[1] = c[1], c[0]
                other = c[0]
                ov = val[abs(other)]
                if (ov if other > 0 else -ov) == 1:
                    j += 1
                    continue
                for k in range(2, len(c)):
                    lk = c[k]
                    vk = val[abs(lk)]
                    if (vk if lk > 0 else -vk) != -1:
                        c[1], c[k] = lk, c[1]
                        watches.setdefault(lk, []).append(ci)
                        wl[j] = wl[-1]
                        wl.pop()
                        break
                else:
                    if (ov if other > 0 else -ov) == -1:
                        self.qhead = len(self.trail)
                        return ci
                    self.stats.propagations += 1
                    self._enqueue(other, ci)
                    j += 1
        return -1

    def _bump(self, v: int) -> None:
        self.activity[v] += self.inc
        if self.activity[v] > 1e100:
            self.activity = [a * 1e-100 for a in self.activity]
            self.inc *= 1e-100
            self.heap = [(-self.activity[u], u) for u in range(1, self.n + 1) if self.val[u] == 0]
            heapq.heapify(self.heap)
        if self.val[v] == 0:
            heapq.heappush(self.heap, (-self.activity[v], v))

    def _analyze(self, confl: int) -> tuple[list[int], int]:
        """Phân tích 1UIP: trả về (mệnh đề học được với literal UIP ở đầu, mức quay lui)."""
        seen = set()
        learnt: list[int] = [0]
        counter = 0
        p = 0
        idx = len(self.trail) - 1
        cur = len(self.trail_lim)
        clause = self.clauses[confl]
        while True:
            for q in clause:
                if q == p:
                    continue
                v = abs(q)
                if v not in seen and self.level[v] > 0:
                    seen.add(v)
                    self._bump(v)
                    if self.level[v] == cur:
                        counter += 1
                    else:
                        learnt.append(q)
            while abs(self.trail[idx]) not in seen:
                idx -= 1
            p = self.trail[idx]
            idx -= 1
            counter -= 1
            if counter == 0:
                break
            clause = self.clauses[self.reason[abs(p)]]
        learnt[0] = -p
        if len(learnt) == 1:
            return learnt, 0
        best = max(range(1, len(learnt)), key=lambda i: self.level[abs(learnt[i])])
        learnt[1], learnt[best] = learnt[best], learnt[1]
        return learnt, self.level[abs(learnt[1])]

    def _cancel_until(self, lvl: int) -> None:
        if len(self.trail_lim) <= lvl:
            return
        stop = self.trail_lim[lvl]
        for i in range(len(self.trail) - 1, stop - 1, -1):
            v = abs(self.trail[i])
            self.phase[v] = self.val[v]
            self.val[v] = 0
            self.reason[v] = -1
            heapq.heappush(self.heap, (-self.activity[v], v))
        del self.trail[stop:]
        del self.trail_lim[lvl:]
        self.qhead = len(self.trail)

    def _pick(self) -> int:
        while self.heap:
            _, v = heapq.heappop(self.heap)
            if self.val[v] == 0:
                return v if self.phase[v] == 1 else -v
        return 0

    def solve(self, max_conflicts: int = 0) -> SatResult:
        """Giải; ``max_conflicts > 0`` giới hạn số xung đột (vượt thì ném ``TimeoutError``)."""
        if not self.ok or self._propagate() != -1:
            return SatResult(False, stats=self.stats)
        restart_i = 1
        budget = 100 * luby(restart_i)
        conflicts_since = 0
        while True:
            confl = self._propagate()
            if confl != -1:
                self.stats.conflicts += 1
                conflicts_since += 1
                if max_conflicts and self.stats.conflicts > max_conflicts:
                    raise TimeoutError("vượt giới hạn xung đột")
                if not self.trail_lim:
                    return SatResult(False, stats=self.stats)
                learnt, back = self._analyze(confl)
                self._cancel_until(back)
                if len(learnt) == 1:
                    self._enqueue(learnt[0], -1)
                else:
                    ci = self._attach(learnt)
                    self._enqueue(learnt[0], ci)
                self.inc /= 0.95
                continue
            if conflicts_since >= budget:
                restart_i += 1
                budget = 100 * luby(restart_i)
                conflicts_since = 0
                self._cancel_until(0)
                continue
            lit = self._pick()
            if lit == 0:
                model = {v: self.val[v] == 1 for v in range(1, self.n + 1)}
                return SatResult(True, model, self.stats)
            self.stats.decisions += 1
            self.trail_lim.append(len(self.trail))
            self._enqueue(lit, -1)
