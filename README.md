# PuzzleSAT – giải, gợi ý và sinh câu đố logic bằng SAT

Bài tập lớn học phần Toán rời rạc, **Đề tài 03**. Ứng dụng web (PWA, cài được lên điện thoại
Android/iOS và chạy ngoại tuyến) cho 4 loại câu đố: **Sudoku** (4×4, 9×9, 16×16), **Nonogram**,
**Star Battle** và **Kakuro**. Ứng dụng nhập đề bằng chạm hoặc chụp ảnh, giải bằng nhiều bộ giải
tự cài đặt, gợi ý từng bước kèm lý do, kiểm tra nghiệm duy nhất, sinh đề theo độ khó, tìm đề ít
gợi ý nhất và thống kê lịch sử giải.

## Chạy nhanh
> **Live Demo:** https://puzzlesat-1.onrender.com/
## Kiến trúc (R2)

| Lớp | Thư mục | Nội dung |
|---|---|---|
| Thư viện lõi | `puzzlesat/` | `cnf.py` (CNF, DIMACS, AMO theo cặp / Sinz, ≤k / ≥k / đúng k bằng bộ đếm tuần tự), `sat.py` (DPLL hai literal canh), `cdcl.py` (CDCL 1UIP, VSIDS, khởi động lại Luby), `backtrack.py` (MRV bitmask), `dlx.py` (Dancing Links), `puzzles/` (mã hóa 4 loại câu đố), `solve.py` (giải, kiểm tra duy nhất, nghiệm thứ hai), `inference.py` (UP / thăm dò literal / hai mức, gợi ý và chấm độ khó), `generate.py`, `minclues.py` (tập không tránh được + tập chạm), `reduction.py` (Latin → Sudoku), `vision.py` (nhận dạng lưới từ ảnh) |
| Dịch vụ | `service/` | FastAPI + SQLite: `/api/solve`, `/compare`, `/hint`, `/rate`, `/generate`, `/fewest`, `/recognize`, `/history`, `/stats` |
| Giao diện | `web/` | Vue 3 PWA (đóng gói sẵn, không cần Internet), service worker, bộ giải JS ngoại tuyến |
| Hình thức hóa | `lean/` | Lean 4.20, không `sorry`: đúng đắn và kích thước 3n−4 của AMO Sinz, duy nhất ⇔ CNF ∧ ¬σ không thỏa |

Mọi thuật toán lõi do nhóm tự cài đặt. PySAT (MiniSat 2.2) chỉ dùng trong `tests/` và `bench/` làm
bộ giải đối chứng (R1).

## Kiểm thử và thực nghiệm

```bash
pip install -r requirements-dev.txt
pytest --cov                        # 106 ca kiểm thử + độ phủ nhánh (ngưỡng 85 %)
mypy                                # kiểm tra kiểu tĩnh (strict)
python -m bench.n1_sudoku           # N1: toàn bộ 49 158 đề 17 gợi ý, so với PySAT
node bench/n1_js.mjs                # N1: bộ giải JS (chạy trên điện thoại)
python -m bench.fetch_webpbn --count 200   # tải 200 Nonogram webpbn vào data/nonograms/ (chạy trên máy nhóm)
python -m bench.n1_nonogram         # N1: Nonogram (data/nonograms/ hoặc 200 đề tổng hợp)
python -m bench.n1_nonogram --dir <thư mục .g> --name n1_nonogram_survey   # bộ khảo sát Wolter
python -m bench.n3_photos           # N3: ảnh tự chụp (data/photos/)
python -m bench.n3_players --db puzzlesat.db   # N3: Spearman cấp độ khó – thời gian
python -m bench.n2_minclues 900 3   # N2: 20 lưới, giới hạn 900 s/lưới, 3 tiến trình
python -m bench.profile_solvers     # R8: cProfile + trước/sau tối ưu
python -m bench.encodings_levels    # so sánh mã hóa AMO, phân bố mức suy diễn
python -m bench.mutation puzzlesat/cnf.py tests/test_cnf_sat.py   # kiểm thử đột biến
python -m bench.figures             # vẽ hình cho báo cáo
cd lean && lake build               # kiểm tra chứng minh Lean 4
cd report && xelatex main.tex       # biên dịch báo cáo (chạy 2 lần)
```

Mọi bộ sinh ngẫu nhiên dùng hạt giống cố định. Kết quả được ghi vào `results/`. Nguồn dữ liệu và
giấy phép ghi trong `data/README.md`.

## Kết quả hiện có (máy 4 lõi x86_64, Python 3.13)

| Tiêu chí | Kết quả |
|---|---|
| Kiểm thử | 106 ca đạt, độ phủ nhánh lõi + dịch vụ 97,5 %; mypy strict sạch |
| Kiểm thử đột biến `cnf.py` | 92 / 101 đột biến bị phát hiện (91 %) |
| N1: 49 158 đề 17 gợi ý | 100 % giải đúng và duy nhất; MRV-C trung vị 0,13 ms so với PySAT 9,0 ms (nhanh hơn ≈ 70 lần, yêu cầu ≤ 2 lần chậm hơn) |
| N1: bộ giải JS (điện thoại) | trung bình 0,10 ms/đề trên cả 49 158 đề (yêu cầu < 0,1 s) |
| N1: Nonogram | bộ khảo sát Wolter (31 câu webpbn khó): CDCL đúng 23/31 trong 100 s, chậm hơn MiniSat ≈ 43 lần (chưa đạt phần tốc độ); 200/200 trên đề tổng hợp |
| N2: đề sinh ra | mọi đề được kiểm tra lại bằng PySAT là duy nhất |
| N2: 17 gợi ý | 11 / 20 lưới, giới hạn 15 phút/lưới (yêu cầu ≥ 10 trong 1 giờ); trung vị 310 s; cả 11 đề được PySAT xác nhận duy nhất |
| R8 | MRV thuần 125 ms → thêm hidden single 0,80 ms → C 0,018 ms (trung vị) |
| Lean 4 | `seqAMO_correct`, `seqAMO_length`, `unique_iff_block_unsat` |
