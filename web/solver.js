// Bộ giải Sudoku N×N chạy ngay trên thiết bị (chế độ ngoại tuyến của ứng dụng di động).
// Cùng thuật toán với puzzlesat/backtrack.py và native/sudoku_native.c: quay lui MRV + chữ số duy nhất,
// mặt nạ bit. Trả về tối đa `limit` lời giải và số nút duyệt.
(function (root) {
  function solveSudoku(grid, limit) {
    limit = limit || 2;
    const N = grid.length, n = Math.round(Math.sqrt(N)), ALL = (1 << N) - 1;
    const cells = [], rows = new Array(N).fill(0), cols = new Array(N).fill(0), boxes = new Array(N).fill(0);
    const R = [], C = [], B = [];
    for (let i = 0; i < N * N; i++) {
      R.push(Math.floor(i / N)); C.push(i % N);
      B.push(Math.floor(Math.floor(i / N) / n) * n + Math.floor((i % N) / n));
    }
    const units = [];
    for (let r = 0; r < N; r++) { const u = []; for (let c = 0; c < N; c++) u.push(r * N + c); units.push(u); }
    for (let c = 0; c < N; c++) { const u = []; for (let r = 0; r < N; r++) u.push(r * N + c); units.push(u); }
    for (let br = 0; br < n; br++) for (let bc = 0; bc < n; bc++) {
      const u = []; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) u.push((br * n + i) * N + bc * n + j);
      units.push(u);
    }
    const pc = (m) => { let k = 0; while (m) { m &= m - 1; k++; } return k; };
    const ctz = (m) => 31 - Math.clz32(m & -m);
    const cand = (i) => ALL & ~(rows[R[i]] | cols[C[i]] | boxes[B[i]]);
    const place = (i, d) => { const b = 1 << (d - 1); cells[i] = d; rows[R[i]] |= b; cols[C[i]] |= b; boxes[B[i]] |= b; };
    const unplace = (i) => { const b = ~(1 << (cells[i] - 1)); cells[i] = 0; rows[R[i]] &= b; cols[C[i]] &= b; boxes[B[i]] &= b; };
    for (let i = 0; i < N * N; i++) {
      cells.push(0);
      const d = grid[R[i]][C[i]];
      if (d) {
        if (cand(i) & (1 << (d - 1))) place(i, d); else return { solutions: [], nodes: 0, invalid: true };
      }
    }
    const sols = []; let nodes = 0;
    function singles(stack) {
      let changed = true;
      while (changed) {
        changed = false;
        for (const u of units) {
          let once = 0, twice = 0, used = 0;
          for (const i of u) {
            if (cells[i]) used |= 1 << (cells[i] - 1);
            else { const m = cand(i); if (!m) return false; twice |= once & m; once |= m; }
          }
          if ((once | used) !== ALL) return false;
          const single = once & ~twice;
          if (!single) continue;
          for (const i of u) {
            if (cells[i]) continue;
            const m = cand(i) & single;
            if (!m) continue;
            if (m & (m - 1)) return false;
            place(i, ctz(m) + 1); stack.push(i); changed = true;
          }
        }
      }
      return true;
    }
    function rec() {
      nodes++;
      const stack = [];
      let stop = false;
      if (singles(stack)) {
        let best = -1, bc = N + 1, bm = 0;
        for (let i = 0; i < N * N; i++) {
          if (cells[i]) continue;
          const m = cand(i), c = pc(m);
          if (c < bc) { bc = c; best = i; bm = m; if (c <= 1) break; }
        }
        if (best < 0) {
          const g = []; for (let r = 0; r < N; r++) g.push(cells.slice(r * N, r * N + N));
          sols.push(g); stop = sols.length >= limit;
        } else if (bc > 0) {
          while (bm && !stop) { const d = ctz(bm) + 1; bm &= bm - 1; place(best, d); stop = rec(); unplace(best); }
        }
      }
      for (let k = stack.length - 1; k >= 0; k--) unplace(stack[k]);
      return stop;
    }
    rec();
    return { solutions: sols, nodes };
  }
  root.solveSudoku = solveSudoku;
  if (typeof module !== 'undefined') module.exports = { solveSudoku };
})(typeof self !== 'undefined' ? self : this);
