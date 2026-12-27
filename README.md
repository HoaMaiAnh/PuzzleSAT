# PuzzleSAT – giải, gợi ý và sinh câu đố logic bằng SAT

Bài tập lớn học phần Toán rời rạc, **Đề tài 03**.

PuzzleSAT là ứng dụng web (PWA, cài được lên điện thoại Android/iOS) cho 4 loại câu đố:
**Sudoku** (4×4, 9×9, 16×16), **Nonogram**, **Star Battle** và **Kakuro**.

## Tính năng

- Nhập đề bằng cách chạm hoặc chụp ảnh.
- Giải bằng nhiều bộ giải tự cài đặt và so sánh giữa chúng.
- Gợi ý từng bước kèm lý do.
- Kiểm tra tính duy nhất của nghiệm.
- Sinh đề theo độ khó và tìm đề ít gợi ý nhất.
- Lưu lịch sử và thống kê quá trình giải.
- Giải Sudoku ngay cả khi mất mạng.

## Chạy nhanh

```bash
pip install -r requirements.txt
uvicorn service.app:app --port 8000
# mở http://localhost:8000  (tài liệu API: http://localhost:8000/docs)
```

Hoặc bằng Docker:

```bash
docker build -t puzzlesat . && docker run -p 8000:8000 puzzlesat
```

Trên điện thoại, mở địa chỉ máy chủ rồi chọn “Thêm vào màn hình chính”. Bộ giải Sudoku JavaScript
trong `web/solver.js` vẫn chạy khi mất mạng.

Phần C (`puzzlesat/native/`) được biên dịch tự động bằng `cc` ở lần chạy đầu. Nếu máy không có
trình biên dịch, chương trình dùng bản Python tương đương. Đặt `PUZZLESAT_NO_NATIVE=1` để tắt phần C,
và `PUZZLESAT_DB` để đổi tệp SQLite lịch sử.

## Kiến trúc

| Lớp | Thư mục | Nội dung |
|---|---|---|
| Thư viện lõi | `puzzlesat/` | `cnf.py` (CNF, DIMACS, AMO theo cặp / Sinz, ≤k / ≥k / đúng k bằng bộ đếm tuần tự), `sat.py` (DPLL hai literal canh), `cdcl.py` (CDCL 1UIP, VSIDS, khởi động lại Luby), `backtrack.py` (MRV bitmask), `dlx.py` (Dancing Links), `puzzles/` (mã hóa 4 loại câu đố), `solve.py` (giải, kiểm tra duy nhất, nghiệm thứ hai), `inference.py` (UP / thăm dò literal / hai mức, gợi ý và chấm độ khó), `generate.py`, `minclues.py` (tập không tránh được + tập chạm), `reduction.py` (Latin → Sudoku), `vision.py` (nhận dạng lưới từ ảnh) |
| Dịch vụ | `service/` | FastAPI + SQLite: `/api/solve`, `/compare`, `/hint`, `/rate`, `/generate`, `/fewest`, `/recognize`, `/history`, `/stats` |
| Giao diện | `web/` | Vue 3 PWA (đóng gói sẵn, không cần Internet), service worker, bộ giải JS ngoại tuyến |
| Hình thức hóa | `lean/` | Lean 4.20, không `sorry`: đúng đắn và kích thước 3n−4 của AMO Sinz, duy nhất ⇔ CNF ∧ ¬σ không thỏa |

Mọi thuật toán lõi do nhóm tự cài đặt. PySAT (MiniSat 2.2) chỉ dùng trong `tests/` và `bench/` làm
bộ giải đối chứng.

## Kết quả thực nghiệm

Đo trên máy 4 lõi x86_64, Python 3.13.

| Nội dung | Kết quả |
|---|---|
| Kiểm thử | 106 ca đạt, độ phủ nhánh lõi + dịch vụ 97,5 %; mypy strict sạch |
| Kiểm thử đột biến `cnf.py` | Phát hiện 92 / 101 đột biến (91 %) |
| Sudoku 17 gợi ý (49 158 đề) | Giải đúng và duy nhất 100 %; MRV-C trung vị 0,13 ms so với PySAT 9,0 ms (nhanh hơn ≈ 70 lần) |
| Bộ giải JavaScript | Trung bình 0,10 ms/đề trên cả 49 158 đề |
| Nonogram | Đề tổng hợp: đúng 200/200. Bộ khảo sát Wolter (31 câu webpbn khó): CDCL đúng 23/31 trong 100 s, chậm hơn MiniSat ≈ 43 lần |
| Sinh đề | Mọi đề được PySAT xác nhận có nghiệm duy nhất |
| Tìm đề 17 gợi ý | Đạt trên 11 / 20 lưới (giới hạn 15 phút/lưới), trung vị 310 s |
| Tối ưu bộ giải (trung vị) | MRV thuần 125 ms → thêm hidden single 0,80 ms → C 0,018 ms |
| Lean 4 | Chứng minh `seqAMO_correct`, `seqAMO_length`, `unique_iff_block_unsat` |

## Kiểm thử và tái lập thực nghiệm

```bash
pip install -r requirements-dev.txt
pytest --cov                        # kiểm thử + độ phủ nhánh (ngưỡng 85 %)
mypy                                # kiểm tra kiểu tĩnh (strict)
python -m bench.n1_sudoku           # Sudoku 17 gợi ý, so với PySAT
node bench/n1_js.mjs                # bộ giải JavaScript
python -m bench.fetch_webpbn --count 200   # tải Nonogram webpbn vào data/nonograms/
python -m bench.n1_nonogram         # Nonogram (data/nonograms/ hoặc 200 đề tổng hợp)
python -m bench.n1_nonogram --dir <thư mục .g> --name n1_nonogram_survey   # bộ khảo sát Wolter
python -m bench.n3_photos           # nhận dạng ảnh (data/photos/)
python -m bench.n3_players --db puzzlesat.db   # tương quan Spearman: độ khó – thời gian giải
python -m bench.n2_minclues 900 3   # tìm đề ít gợi ý: 20 lưới, 900 s/lưới, 3 tiến trình
python -m bench.profile_solvers     # cProfile, so sánh trước/sau tối ưu
python -m bench.encodings_levels    # so sánh mã hóa AMO, phân bố mức suy diễn
python -m bench.mutation puzzlesat/cnf.py tests/test_cnf_sat.py   # kiểm thử đột biến
python -m bench.figures             # vẽ hình cho báo cáo
cd lean && lake build               # kiểm tra chứng minh Lean 4
cd report && xelatex main.tex       # biên dịch báo cáo (chạy 2 lần)
```
