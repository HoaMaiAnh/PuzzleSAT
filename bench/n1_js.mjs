// N1 (điện thoại): đo bộ giải JavaScript chạy trên thiết bị với bộ 17 gợi ý.
// node bench/n1_js.mjs [số_câu_đố]   — chạy trên máy tính bằng Node; trên điện thoại dùng trang /bench.html
import { createRequire } from 'module';
import { readFileSync } from 'fs';
const require = createRequire(import.meta.url);
const { solveSudoku } = require('../web/solver.js');
const lines = readFileSync(new URL('../data/sudoku17.txt', import.meta.url), 'utf8').split(/\s+/).filter(Boolean);
const limit = Number(process.argv[2] || lines.length);
const times = []; let ok = 0;
for (const line of lines.slice(0, limit)) {
  const g = []; for (let r = 0; r < 9; r++) g.push([...line.slice(r * 9, r * 9 + 9)].map((ch) => (ch === '.' ? 0 : +ch)));
  const t = performance.now();
  const res = solveSudoku(g, 2);
  times.push(performance.now() - t);
  if (res.solutions.length === 1) ok++;
}
times.sort((a, b) => a - b);
const q = (p) => times[Math.floor(p * (times.length - 1))];
console.log(JSON.stringify({ n: times.length, unique: ok, mean_ms: times.reduce((a, b) => a + b, 0) / times.length,
  median_ms: q(0.5), q1_ms: q(0.25), q3_ms: q(0.75), max_ms: times[times.length - 1] }));
