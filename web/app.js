/* Giao diện PuzzleSAT (lớp iii, R2). Vue 3 bản đóng gói sẵn, không cần Internet. */
const { createApp } = Vue;
// [điểm mỗi ô đúng, điểm trừ mỗi lần sai] – phải khớp service/ranking.py
const MAX_ERRORS = 3;
const POINTS = { sudoku: [10, 5], kakuro: [15, 5], nonogram: [5, 5], starbattle: [30, 10] };
const SYM = '123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const COLORS = ['#f4cccc', '#d9ead3', '#cfe2f3', '#fff2cc', '#d9d2e9', '#fce5cd', '#d0e0e3', '#ead1dc',
  '#e6b8af', '#b6d7a8', '#9fc5e8', '#ffe599', '#b4a7d6', '#f9cb9c'];
const empty = (h, w, v = 0) => Array.from({ length: h }, () => Array(w).fill(v));
const parseClue = (s) => String(s || '').split(/[\s,]+/).filter(Boolean).map(Number).filter((x) => x > 0);

async function api(path, body, isForm) {
  const opt = body === undefined ? {} : {
    method: 'POST',
    headers: isForm ? {} : { 'Content-Type': 'application/json' },
    body: isForm ? body : JSON.stringify(body),
  };
  opt.headers = { ...opt.headers, 'X-Token': localStorage.getItem('token') || '' };
  const r = await fetch(path, opt);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)) : r.statusText || `Máy chủ báo lỗi (mã ${r.status})`);
  return data;
}

createApp({
  data() {
    return {
      tabs: [{ id: 'play', name: 'Câu đố' }, { id: 'gen', name: 'Tạo đề' }, { id: 'hist', name: 'Lịch sử' }],
      user: localStorage.getItem('user') || '', toast: '', 
      board: [], boardKind: '', boardError: '', unregistered: false, peeked: {},
      menu: true, pick: 'sudoku', pickSize: 9, pickLevel: null, genSdSize: 9,
      games: [{ id: 'sudoku', name: 'Sudoku', icon: '🔢', desc: 'Điền số không trùng' },
        { id: 'nonogram', name: 'Nonogram', icon: '🖼️', desc: 'Tô ô ra hình' },
        { id: 'starbattle', name: 'Star Battle', icon: '⭐', desc: 'Đặt sao theo vùng' },
        { id: 'kakuro', name: 'Kakuro', icon: '➕', desc: 'Ô chữ bằng phép cộng' }],
      tab: 'play', kind: 'sudoku', mode: 'edit', offline: !navigator.onLine, busy: false,
      msg: '', msgKind: '', over: false, marks: {}, good: 0, bad: 0, seen: {}, final: null, pending: {}, cmpRows: [], shown: null, diff: [], wrong: [], hintCell: null,
      // Sudoku
      sdSize: 9, sd: empty(9, 9), play: empty(9, 9), sel: null,
      // Nonogram
      ngH: 6, ngW: 7, ngRowsText: [], ngColsText: [], ngRows: [], ngCols: [],
      // Star Battle
      sbN: 6, sbK: 1, sbReg: empty(6, 6), paint: 0, regionColors: COLORS, letters: LETTERS,
      // Kakuro
      kkH: 5, kkW: 5, kk: empty(5, 5, '#'),
      // ván chơi
      t0: 0, now: 0, hints: 0, solution: null, level: null,
      genKind: 'sudoku', genLevel: null, genSize: 8, genSeed: null,
      player: localStorage.getItem('player') || 'khach', history: [], stats: [],
      solverName: { dpll: 'DPLL (CNF)', cdcl: 'CDCL (học mệnh đề)', mrv: 'Quay lui MRV', dlx: 'Thuật toán X (dancing links)', 'mrv-c': 'Quay lui MRV (C)' },
      examples: {},
    };
  },
  computed: {
    totalPoints() {
      const best = {};
      this.history.forEach((h) => { best[h.puzzle] = Math.max(best[h.puzzle] || 0, h.points || 0); });
      return Object.values(best).reduce((a, b) => a + b, 0);
    },
    points() {
      if (this.final !== null) return this.final;
      const [p, q] = POINTS[this.kind];
      return Math.max(0, this.good * p - this.bad * q - this.hints * 20);
    },
    clock() {
      const s = Math.max(0, Math.floor((this.now - this.t0) / 1000));
      return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
    },
    padDigits() { return this.kind === 'kakuro' ? [1, 2, 3, 4, 5, 6, 7, 8, 9] : Array.from({ length: this.sdSize }, (_, i) => i + 1); },
  },
  async mounted() {
    this.toast = sessionStorage.getItem('toast') || '';
    sessionStorage.removeItem('toast');
    setTimeout(() => { this.toast = ''; }, 4000);
    window.addEventListener('online', () => { this.offline = false; });
    window.addEventListener('offline', () => { this.offline = true; });
    setInterval(() => { this.now = Date.now(); }, 500);
    try { this.examples = (await api('/api/kinds')).examples; } catch (e) { this.offline = true; }
    this.loadExample();
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
  },
  methods: {
    sym(v) { return SYM[v - 1] || ''; },
    clearScore() {
      Object.values(this.pending).forEach(clearTimeout);
      this.marks = {}; this.good = 0; this.bad = 0; this.seen = {}; this.final = null; this.pending = {}; this.over = false;
    },
    // Chấm một ô: đúng thì xanh và cộng điểm (mỗi ô một lần), sai thì đỏ và trừ điểm.
    judge(r, c) {
      const key = `${r},${c}`;
      clearTimeout(this.pending[key]); delete this.pending[key];
      const v = this.play[r][c];
      if (!v || !this.solution || this.mode !== 'play' || this.peeked[JSON.stringify(this.puzzleDict())]) return;
      const S = this.solution[r][c];
      const binary = this.kind === 'nonogram' || this.kind === 'starbattle';
      const ok = binary ? (v === 1) === (S === 1) : v === S;
      this.marks[key] = ok ? 'good' : 'bad';
      const id = ok ? key : `${key}:${v}`;
      if (this.seen[id]) return;
      this.seen[id] = true;
      if (!ok) { this.bad++; if (this.bad >= MAX_ERRORS) { this.submit(true); return; } }
      else if (!binary || v === 1) this.good++; // dấu ✕ đúng không cộng điểm
    },
    // Nộp bài: chốt điểm các ô đã đúng, kể cả khi chưa giải xong.
    submit(outOfLives = false) {
      if (this.over || this.mode !== 'play') return;
      if (!this.solution || this.peeked[JSON.stringify(this.puzzleDict())]) { this.say('Ván này không tính điểm (đã xem lời giải hoặc đã nộp). Hãy chơi đề mới.', 'warn'); return; }
      if (!outOfLives) Object.keys(this.pending).forEach((k) => this.judge(...k.split(',').map(Number)));
      if (this.over) return;
      if (!outOfLives && !this.good) { this.say('Chưa có ô đúng nào để nộp.', 'warn'); return; }
      this.over = true;
      Object.values(this.pending).forEach(clearTimeout); this.pending = {};
      this.final = this.points;
      const head = outOfLives ? `Hết ${MAX_ERRORS} lượt sai, ván kết thúc.` : 'Đã nộp bài.';
      this.save(false, `${head} <b>${this.final} điểm</b> (${this.good} ô đúng, ${this.bad} lần sai).`);
    },
    async save(solved, text) {
      const body = { player: this.user || this.player, kind: this.kind, puzzle: JSON.stringify(this.puzzleDict()),
        seconds: (Date.now() - this.t0) / 1000, level: this.level, hints: this.hints, mistakes: this.bad, solved,
        correct: solved ? null : this.good };
      this.solution = null; this.over = true;
      if (!solved && !this.good) { this.say(`${text} Chưa có điểm để lưu.`, 'warn'); return; }
      try {
        await api('/api/history', body);
        this.say(`${text} ${this.user ? 'Đã lưu, bấm 🏆 Xếp hạng để xem tổng điểm.' : 'Bạn đang chơi khách nên không lên bảng xếp hạng.'}`, 'ok');
      } catch (e) { this.say(`${text} Không lưu được: ${e.message}`, 'err'); }
    },
    say(html, kind = '') { this.msg = html; this.msgKind = kind; },
    // ------------------------------------------------------------ tải ví dụ / dựng câu đố
    loadExample() {
      this.reset();
      const ex = this.examples[this.kind];
      if (this.kind === 'sudoku') {
        const t = ex ? ex.text : '..9748...7.........2.1.9.....7...24..64.1.59..98...3.....8.3.2.........6...2759..';
        this.setSudokuText(t);
      } else if (this.kind === 'nonogram') {
        const rows = ex ? ex.rows : [[2, 2], [7], [7], [5], [3], [1]];
        const cols = ex ? ex.cols : [[2], [4], [5], [5], [5], [4], [2]];
        this.setNono(rows, cols);
      } else if (this.kind === 'starbattle') {
        const regs = ex ? ex.regions : ['AAAABB', 'CCBBBB', 'CCBBBB', 'CCCDDB', 'ECCDDD', 'ECCFDD'];
        this.setStar(regs, ex ? ex.k : 1);
      } else {
        this.setKakuro(ex ? ex.grid : [['#', '8\\', '13\\', '#', '#'], ['\\15', '.', '.', '24\\', '#'],
          ['\\13', '.', '.', '.', '3\\'], ['#', '\\11', '.', '.', '.'], ['#', '#', '\\9', '.', '.']]);
      }
    },
    reset() {
      this.clearScore();
      this.shown = null; this.diff = []; this.wrong = []; this.hintCell = null; this.cmpRows = [];
      this.msg = ''; this.sel = null; this.mode = 'edit'; this.solution = null; this.hints = 0; this.level = null;
    },
    setSudokuText(t) {
      const chars = [...t].filter((ch) => !/\s/.test(ch));
      const N = Math.round(Math.sqrt(chars.length));
      this.sdSize = N;
      this.sd = empty(N, N); this.play = empty(N, N);
      chars.forEach((ch, i) => { const v = SYM.indexOf(ch.toUpperCase()) + 1; this.sd[Math.floor(i / N)][i % N] = v > 0 && v <= N ? v : 0; });
    },
    newSudoku() { this.reset(); this.sd = empty(this.sdSize, this.sdSize); this.play = empty(this.sdSize, this.sdSize); },
    setNono(rows, cols) {
      this.ngH = rows.length; this.ngW = cols.length;
      this.ngRowsText = rows.map((r) => r.join(' ')); this.ngColsText = cols.map((c) => c.join(' '));
      this.syncNono();
    },
    syncNono() {
      this.ngRows = this.ngRowsText.map(parseClue); this.ngCols = this.ngColsText.map(parseClue);
      this.play = empty(this.ngH, this.ngW);
    },
    resizeNono() {
      const fit = (a, n) => Array.from({ length: n }, (_, i) => a[i] || '');
      this.ngRowsText = fit(this.ngRowsText, this.ngH); this.ngColsText = fit(this.ngColsText, this.ngW);
      this.syncNono();
    },
    setStar(regs, k) {
      this.sbN = regs.length; this.sbK = k;
      const labels = [...new Set(regs.join(''))].sort();
      this.sbReg = regs.map((row) => [...row].map((ch) => labels.indexOf(ch)));
      this.play = empty(this.sbN, this.sbN);
    },
    resizeStar() {
      const n = this.sbN;
      this.sbReg = Array.from({ length: n }, (_, r) => Array.from({ length: n }, (_, c) => Math.min(n - 1, Math.floor(r * n / n))));
      this.play = empty(n, n); this.reset();
    },
    setKakuro(g) { this.kkH = g.length; this.kkW = g[0].length; this.kk = g.map((r) => r.slice()); this.play = empty(this.kkH, this.kkW); },
    resizeKakuro() { this.kk = empty(this.kkH, this.kkW, '#'); this.play = empty(this.kkH, this.kkW); this.reset(); },
    puzzleDict() {
      if (this.kind === 'sudoku') return { kind: 'sudoku', grid: this.sd };
      if (this.kind === 'nonogram') return { kind: 'nonogram', rows: this.ngRows, cols: this.ngCols };
      if (this.kind === 'starbattle') {
        return { kind: 'starbattle', k: this.sbK, regions: this.sbReg.map((row) => row.map((g) => LETTERS[g]).join('')) };
      }
      return { kind: 'kakuro', grid: this.kk };
    },
    entries() {
      const out = [];
      this.play.forEach((row, r) => row.forEach((v, c) => {
        if (!v) return;
        if (this.kind === 'nonogram' || this.kind === 'starbattle') out.push([r, c, v === 1 ? 1 : 0]);
        else out.push([r, c, v]);
      }));
      return out;
    },
    // ------------------------------------------------------------ tương tác bảng
    cellClass(r, c) {
      const s = this.sel && this.sel[0] === r && this.sel[1] === c;
      return { sel: s, good: this.marks[`${r},${c}`] === 'good', bad: this.marks[`${r},${c}`] === 'bad', diff: this.isIn(this.diff, r, c), wrong: this.isIn(this.wrong, r, c), hint: this.hintCell && this.hintCell[0] === r && this.hintCell[1] === c };
    },
    isIn(list, r, c) { return list.some((x) => x[0] === r && x[1] === c); },
    boxBorder(r, c) {
      const n = Math.round(Math.sqrt(this.sdSize));
      return { borderTopWidth: r % n === 0 ? '2px' : '1px', borderLeftWidth: c % n === 0 ? '2px' : '1px',
        borderRightWidth: c === this.sdSize - 1 ? '2px' : '1px', borderBottomWidth: r === this.sdSize - 1 ? '2px' : '1px' };
    },
    enter(d) {
      if (!this.sel || (this.over && this.mode === 'play')) return;
      const [r, c] = this.sel;
      if (this.kind === 'sudoku' && this.mode === 'edit') { this.sd[r][c] = d; this.shown = null; this.diff = []; return; }
      if (this.kind === 'sudoku' && this.sd[r][c]) return;
      this.play[r][c] = d; this.wrong = []; this.hintCell = null;
      delete this.marks[`${r},${c}`];
      this.judge(r, c);
      this.checkWin();
    },
    binClass(r, c) {
      const v = (this.play[r] || [])[c];
      const s = this.shown && this.shown[r] ? this.shown[r][c] : 0;
      return { fill: v === 1 || (!v && s === 1 && this.kind === 'nonogram'), cross: v === 2, sol: !v && s === 1,
        good: this.marks[`${r},${c}`] === 'good', bad: this.marks[`${r},${c}`] === 'bad', diff: this.isIn(this.diff, r, c), wrong: this.isIn(this.wrong, r, c), hint: this.hintCell && this.hintCell[0] === r && this.hintCell[1] === c };
    },
    tapBinary(r, c) {
      if (this.mode === 'edit' || this.over) return;
      this.play[r][c] = (this.play[r][c] + 1) % 3; this.wrong = []; this.hintCell = null;
      // Chờ một chút vì mỗi lần chạm đổi trạng thái (tô → ✕ → trống), tránh chấm nhầm khi đang đổi.
      const key = `${r},${c}`;
      delete this.marks[key]; clearTimeout(this.pending[key]);
      this.pending[key] = setTimeout(() => this.judge(r, c), 900);
      this.checkWin();
    },
    starAt(r, c) { return this.play[r][c] === 1 || (this.shown && this.shown[r][c] === 1 && !this.play[r][c]); },
    starStyle(r, c) {
      const g = this.sbReg[r][c], n = this.sbN, R = this.sbReg;
      const b = (rr, cc) => (rr < 0 || cc < 0 || rr >= n || cc >= n || R[rr][cc] !== g ? '3px solid #333' : '1px solid #bbb');
      return { background: COLORS[g % COLORS.length], borderTop: b(r - 1, c), borderBottom: b(r + 1, c), borderLeft: b(r, c - 1), borderRight: b(r, c + 1) };
    },
    tapStar(r, c) {
      if (this.mode === 'edit') { this.sbReg[r][c] = this.paint; this.shown = null; return; }
      this.tapBinary(r, c);
    },
    kakClass(r, c) {
      const t = this.kk[r][c];
      return { black: t === '#', clue: t.includes('\\'), white: t === '.', sel: this.sel && this.sel[0] === r && this.sel[1] === c,
        good: this.marks[`${r},${c}`] === 'good', bad: this.marks[`${r},${c}`] === 'bad', diff: this.isIn(this.diff, r, c), wrong: this.isIn(this.wrong, r, c), hint: this.hintCell && this.hintCell[0] === r && this.hintCell[1] === c };
    },
    tapKakuro(r, c) {
      const t = this.kk[r][c];
      if (this.mode === 'play') { if (t === '.') this.sel = [r, c]; return; }
      if (t === '#') this.kk[r][c] = '.';
      else if (t === '.') {
        const s = prompt('Ô gợi ý: tổng dọc\\tổng ngang (ví dụ 16\\ hoặc \\12 hoặc 23\\7)', '\\');
        this.kk[r][c] = s && s.includes('\\') ? s.trim() : '#';
      } else this.kk[r][c] = '#';
      this.shown = null;
    },
    pasteText() {
      const t = prompt('Dán chuỗi Sudoku (81 ký tự, "." là ô trống):');
      if (t) { this.reset(); this.setSudokuText(t); }
    },
    pasteNon() {
      const t = prompt('Dán nội dung tệp .non (mục rows/columns, mỗi dòng một gợi ý):');
      if (!t) return;
      const rows = [], cols = []; let tgt = null;
      t.split(/\n/).forEach((line) => {
        const l = line.trim(); if (!l) return;
        const key = l.split(/\s+/)[0].toLowerCase();
        if (key === 'rows') { tgt = rows; return; }
        if (key === 'columns') { tgt = cols; return; }
        if (/^\d/.test(l) && tgt) tgt.push(parseClue(l)); else tgt = null;
      });
      if (rows.length && cols.length) { this.reset(); this.setNono(rows, cols); } else this.say('Không đọc được tệp .non', 'err');
    },
    // ------------------------------------------------------------ ván chơi, thời gian, lịch sử
    async startPlay() {
      this.clearScore();
      this.mode = 'play'; this.shown = null; this.diff = []; this.wrong = [];
      this.play = empty(this.play.length || this.sd.length, (this.play[0] || this.sd[0]).length);
      if (this.kind === 'sudoku') this.play = empty(this.sdSize, this.sdSize);
      this.t0 = Date.now(); this.hints = 0; this.solution = null; this.level = null;
      try {
        const r = await this.solveAny();
        if (r.status === 'unique') this.solution = r.solutions[0];
        else this.say('Câu đố không có lời giải duy nhất; vẫn có thể chơi nhưng không lưu thống kê.', 'warn');
        if (!this.offline) this.level = (await api('/api/rate', { puzzle: this.puzzleDict() })).level;
      } catch (e) { this.say(e.message, 'err'); }
    },
    checkWin() {
      if (!this.solution || this.mode !== 'play') return;
      const S = this.solution;
      let done = true;
      for (let r = 0; r < S.length && done; r++) {
        for (let c = 0; c < S[r].length; c++) {
          if (this.kind === 'sudoku') { if ((this.sd[r][c] || this.play[r][c]) !== S[r][c]) { done = false; break; } }
          else if (this.kind === 'kakuro') { if (this.kk[r][c] === '.' && this.play[r][c] !== S[r][c]) { done = false; break; } }
          else if ((this.play[r][c] === 1 ? 1 : 0) !== S[r][c]) { done = false; break; }
        }
      }
      if (!done) return;
      const secs = (Date.now() - this.t0) / 1000;
      Object.keys(this.pending).forEach((k) => this.judge(...k.split(',').map(Number)));
      this.say(`🎉 Hoàn thành trong ${secs.toFixed(1)} giây (${this.hints} gợi ý).`, 'ok');
      if (this.peeked[JSON.stringify(this.puzzleDict())]) { this.say('Hoàn thành! Đề này đã xem lời giải nên không tính điểm.', 'warn'); this.solution = null; return; }
      const [p, q] = POINTS[this.kind];
      const bonus = Math.round(this.good * p * Math.max(0, 300 - secs) / 300) + 20 * (this.level || 0);
      this.final = Math.max(1, this.good * p + bonus - this.bad * q - this.hints * 20);
      this.say(`🎉 Hoàn thành trong ${secs.toFixed(1)} giây: <b>${this.final} điểm</b> (${this.good} ô đúng, ${this.bad} lần sai, ${this.hints} gợi ý, thưởng ${bonus}).`, 'ok');
      this.save(true, `🎉 Hoàn thành trong ${secs.toFixed(1)} giây: <b>${this.final} điểm</b>.`);
    },
    async signOut() {
      try { await api('/api/logout', {}); } catch (e) { /* vẫn đăng xuất trên máy */ }
      localStorage.removeItem('token'); localStorage.removeItem('user');
      this.user = ''; this.player = 'khach'; this.savePlayer(); this.history = []; this.stats = [];
    },
    async openRank() {
      this.menu = false; this.tab = 'rank';
      this.boardError = '';
      try { this.board = (await api(`/api/leaderboard?kind=${this.boardKind}`)).items; } catch (e) { this.board = []; this.boardError = e.message; }
    },
    savePlayer() { localStorage.setItem('player', this.player); },
    async loadHistory() {
      this.savePlayer();
      try {
        const d = await api(`/api/history?player=${encodeURIComponent(this.player)}`);
        this.history = d.items; this.unregistered = !!this.user && !d.registered;
        this.stats = (await api(`/api/stats?player=${encodeURIComponent(this.player)}`)).groups;
      } catch (e) { this.say(e.message, 'err'); }
    },
    // ------------------------------------------------------------ gọi API
    async solveAny() {
      if (this.kind === 'sudoku' && (this.offline || !navigator.onLine)) {
        const t = performance.now();
        const r = solveSudoku(this.sd, 2);
        const status = r.invalid || !r.solutions.length ? 'none' : (r.solutions.length > 1 ? 'multiple' : 'unique');
        const out = { status, solutions: r.solutions, nodes: r.nodes, ms: (performance.now() - t).toFixed(2), solver: 'mrv (trên máy)' };
        if (status === 'multiple') out.diff = this.diffCells(r.solutions[0], r.solutions[1]);
        return out;
      }
      try { return await api('/api/solve', { puzzle: this.puzzleDict() }); } catch (e) {
        if (e instanceof TypeError && this.kind === 'sudoku') { this.offline = true; return this.solveAny(); }
        throw e;
      }
    },
    diffCells(a, b) { const out = []; a.forEach((row, r) => row.forEach((v, c) => { if (v !== b[r][c]) out.push([r, c]); })); return out; },
    async doSolve() {
      this.peeked[JSON.stringify(this.puzzleDict())] = true;
      this.busy = true; this.cmpRows = [];
      try {
        const r = await this.solveAny();
        this.diff = r.diff || [];
        if (r.status === 'none') {
          this.shown = null;
          this.say('Câu đố <b>vô nghiệm</b>' + (r.conflicts && r.conflicts.length ? ' – các ô tô đỏ mâu thuẫn trực tiếp.' : '.'), 'err');
          this.wrong = r.conflicts || [];
        } else if (r.status === 'multiple') {
          this.shown = r.solutions[0];
          const other = r.solutions[1];
          this.say(`Câu đố có <b>nhiều lời giải</b>: hai lời giải khác nhau ở ${r.diff.length} ô (viền cam). ` +
            `Lời giải 1 đang hiển thị; lời giải 2 tại các ô đó: ${r.diff.map(([a, b]) => `(${a + 1},${b + 1})=${other[a][b]}`).join(', ')}.`, 'warn');
        } else {
          this.shown = r.solutions[0];
          this.say(`Lời giải <b>duy nhất</b> (bộ giải ${this.solverName[r.solver] || r.solver}, ${r.nodes} nút, ${r.ms} ms; ` +
            (r.solver === 'dpll' || r.solver === 'cdcl' ? 'đã chứng minh Φ ∧ ¬σ không thỏa được).' : 'đã duyệt hết, không có lời giải thứ hai).'), 'ok');
        }
      } catch (e) { this.say(e.message, 'err'); }
      this.busy = false;
    },
    async doHint() {
      this.busy = true;
      try {
        const r = await api('/api/hint', { puzzle: this.puzzleDict(), entries: this.mode === 'play' ? this.entries() : [] });
        if (r.status === 'wrong') { this.wrong = r.wrong; this.say(r.message + ' (tô đỏ)', 'err'); }
        else if (r.status !== 'ok') this.say(r.message, 'warn');
        else {
          this.hints++; this.hintCell = r.cell; if (r.cell) this.sel = r.cell;
          this.say(`<b>Cấp ${r.level} – ${r.level_name}</b>: ${r.text}.<br>Lý do: ${r.reason}.`, 'ok');
        }
      } catch (e) { this.say(e.message, 'err'); }
      this.busy = false;
    },
    async doRate() {
      this.busy = true;
      try {
        const r = await api('/api/rate', { puzzle: this.puzzleDict() });
        this.say(`Độ khó: <b>cấp ${r.level}</b> (${r.level_name}).`, 'ok');
      } catch (e) { this.say(e.message, 'err'); }
      this.busy = false;
    },
    async doCompare() {
      this.busy = true;
      try { this.cmpRows = (await api('/api/compare', { puzzle: this.puzzleDict() })).rows; this.msg = ''; } catch (e) { this.say(e.message, 'err'); }
      this.busy = false;
    },
    async doFewest() {
      this.busy = true;
      this.say('Đang tìm câu đố ít gợi ý nhất (tối đa 20 giây)…');
      try {
        let full = this.sd;
        if (this.sd.flat().some((v) => !v)) {
          const s = await this.solveAny();
          if (s.status !== 'unique') throw new Error('Cần câu đố có lời giải duy nhất hoặc lưới đầy đủ');
          full = s.solutions[0];
        }
        const r = await api('/api/fewest', { grid: full, time_limit: 20 });
        this.reset(); this.sd = r.puzzle; this.play = empty(this.sdSize, this.sdSize);
        this.say(`Tìm được câu đố <b>${r.clues} gợi ý</b> sau ${r.seconds} s` + (r.proved_minimum ? ' – đã chứng minh là ít nhất (duyệt hết cỡ nhỏ hơn).' : ' (chưa chứng minh tối ưu).') +
          ` Tiến trình: ${r.history.map((h) => `${h[0]} gợi ý @${h[1].toFixed(1)}s`).join(' → ')}.`, 'ok');
      } catch (e) { this.say(e.message, 'err'); }
      this.busy = false;
    },
    choose(id) { this.pick = id; this.pickSize = { sudoku: 9, nonogram: 8, starbattle: 6 }[id]; this.msg = ''; },
    async startGame() {
      this.savePlayer();
      if (this.pick === 'kakuro') { this.kind = 'kakuro'; this.loadExample(); } else {
        this.genKind = this.pick; this.genLevel = this.pickLevel; this.genSeed = null;
        if (this.pick === 'sudoku') this.genSdSize = this.pickSize; else this.genSize = this.pickSize;
        await this.doGenerate();
        this.genSdSize = 9;
        if (this.msgKind === 'err') return;
      }
      this.tab = 'play'; this.menu = false;
      await this.startPlay();
    },
    manual() { this.savePlayer(); this.kind = this.pick; this.loadExample(); this.tab = 'play'; this.menu = false; },
    async doGenerate() {
      this.msg = '';
      if (this.genKind !== 'sudoku') {
        const [lo, hi] = this.genKind === 'nonogram' ? [3, 15] : [5, 10];
        if (!Number.isInteger(this.genSize) || this.genSize < lo || this.genSize > hi) { this.say(`Cỡ phải từ ${lo} đến ${hi}.`, 'err'); return; }
      }
      this.busy = true;
      try {
        const body = { kind: this.genKind, level: this.genKind === 'sudoku' ? this.genLevel : null,
          size: this.genKind === 'sudoku' ? this.genSdSize : this.genSize, seed: this.genSeed || null };
        const r = await api('/api/generate', body);
        this.kind = this.genKind; this.reset(); this.tab = 'play';
        const p = r.puzzle;
        if (p.kind === 'sudoku') { this.sdSize = p.grid.length; this.sd = p.grid; this.play = empty(this.sdSize, this.sdSize); }
        else if (p.kind === 'nonogram') this.setNono(p.rows, p.cols);
        else this.setStar(p.regions, p.k);
        this.say(`Đã sinh câu đố cấp ${r.level} (${r.level_name}), hạt giống ${r.seed}. Lời giải duy nhất đã được kiểm tra.`, 'ok');
      } catch (e) { this.say(e.message, 'err'); }
      this.busy = false;
    },
    async recognize(ev) {
      const f = ev.target.files[0]; if (!f) return;
      this.busy = true; this.say('Đang nhận dạng lưới…');
      try {
        const fd = new FormData(); fd.append('image', f); fd.append('size', this.sdSize);
        const r = await api('/api/recognize', fd, true);
        this.reset(); this.sd = r.grid; this.play = empty(this.sdSize, this.sdSize);
        const low = r.confidence.flat().filter((x) => x < 0.67).length;
        this.say(`Đã nhận dạng ${r.grid.flat().filter(Boolean).length} chữ số. Hãy <b>kiểm tra và sửa</b> trước khi giải` +
          (low ? ` (${low} ô độ tin cậy thấp).` : '.'), 'warn');
      } catch (e) { this.say('Nhận dạng thất bại: ' + e.message, 'err'); }
      ev.target.value = ''; this.busy = false;
    },
  },
}).mount('#app');
