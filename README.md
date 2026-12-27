[README_PuzzleSAT (1).md](https://github.com/user-attachments/files/36895514/README_PuzzleSAT.1.md)
<div align="center">
  <img src="web/icon.svg" width="110" alt="PuzzleSAT logo" />
  <h1>PuzzleSAT</h1>
  <p><strong>Giải · Gợi ý · Sinh câu đố logic bằng SAT</strong></p>
  <p>
    Một ứng dụng web/PWA dành cho các câu đố logic — kết hợp mô hình hóa CNF,
    nhiều bộ giải tự cài đặt và các công cụ hỗ trợ người chơi.
  </p>
  <p>
    <img src="https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/Vue-3-42B883?logo=vue.js&logoColor=white" alt="Vue 3" />
    <img src="https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/PWA-Offline--ready-5A0FC8?logo=pwa&logoColor=white" alt="PWA" />
    <img src="https://img.shields.io/badge/SAT-CNF%20%7C%20DPLL%20%7C%20CDCL-243B6B" alt="SAT" />
    <img src="https://img.shields.io/badge/Lean-4-7F52FF" alt="Lean 4" />
  </p>
  <p>
    <a href="#tính-năng">Tính năng</a> ·
    <a href="#giao-diện">Giao diện</a> ·
    <a href="#kiến-trúc">Kiến trúc</a> ·
    <a href="#cài-đặt">Cài đặt</a> ·
    <a href="#kiểm-thử-và-thực-nghiệm">Thực nghiệm</a>
  </p>
</div>

---

## Tổng quan

PuzzleSAT là bài tập lớn học phần **Toán rời rạc – Đề tài 03**. Dự án mô hình hóa các câu đố logic thành bài toán **Boolean Satisfiability (SAT)**, sau đó sử dụng các bộ giải để tìm lời giải, tạo gợi ý và sinh đề.

Ứng dụng hỗ trợ **Sudoku (4×4, 9×9, 16×16), Nonogram, Star Battle và Kakuro**. Người dùng có thể nhập đề trực tiếp hoặc từ ảnh, xem lời giải và các bước suy luận, kiểm tra tính duy nhất của nghiệm, cũng như theo dõi lịch sử giải.

## Tính năng

<table>
  <tr>
    <td width="50%">
      <h3>🧩 Giải câu đố</h3>
      Hỗ trợ Sudoku, Nonogram, Star Battle và Kakuro với các bộ giải được nhóm tự cài đặt.
    </td>
    <td width="50%">
      <h3>💡 Gợi ý theo bước</h3>
      Đưa ra gợi ý kèm lý do suy luận, hỗ trợ người chơi hiểu cách giải.
    </td>
  </tr>
  <tr>
    <td>
      <h3>🎲 Sinh đề</h3>
      Tạo câu đố theo độ khó và hỗ trợ tìm Sudoku có số lượng gợi ý ít.
    </td>
    <td>
      <h3>📷 Nhập đề từ ảnh</h3>
      Nhận dạng lưới câu đố từ hình ảnh để đưa vào quy trình giải.
    </td>
  </tr>
  <tr>
    <td>
      <h3>🔍 Kiểm tra nghiệm duy nhất</h3>
      Xác minh nghiệm bằng cách kiểm tra khả năng tồn tại nghiệm thứ hai.
    </td>
    <td>
      <h3>📊 So sánh và lịch sử</h3>
      So sánh các bộ giải, lưu lịch sử và xem thống kê quá trình giải.
    </td>
  </tr>
</table>

## Giao diện

<p align="center">
  <strong>PuzzleSAT hỗ trợ bốn loại câu đố logic</strong><br />
  <sub>Chọn loại trò chơi để khám phá cách mô hình hóa và giải bằng SAT.</sub>
</p><table>
  <tr>
    <td align="center" width="50%">
      <img src="web/assets/sudoku.svg" width="100%" alt="Minh họa bảng Sudoku" /><br />
      <h3>🔢 Sudoku</h3>
      <sub>Điền chữ số sao cho mỗi hàng, cột và vùng chứa các số không lặp.</sub>
    </td>
    <td align="center" width="50%">
      <img src="web/assets/nonogram.svg" width="100%" alt="Minh họa câu đố Nonogram" /><br />
      <h3>🟩 Nonogram</h3>
      <sub>Tô các ô theo gợi ý số ở hàng và cột để khám phá hình ẩn.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="web/assets/starbattle.svg" width="100%" alt="Minh họa câu đố Star Battle" /><br />
      <h3>⭐ Star Battle</h3>
      <sub>Đặt sao theo quy tắc hàng, cột, vùng và khoảng cách giữa các sao.</sub>
    </td>
    <td align="center" width="50%">
      <img src="web/assets/kakuro.svg" width="100%" alt="Minh họa câu đố Kakuro" /><br />
      <h3>➕ Kakuro</h3>
      <sub>Điền chữ số để đạt tổng gợi ý, không lặp số trong mỗi nhóm.</sub>
    </td>
  </tr>
</table><p align="center">
  <sub>Hình minh họa được thiết kế riêng cho README; giao diện thao tác thực tế có thể khác tùy màn hình và trạng thái trò chơi.</sub>
</p>

## Kiến trúc

```mermaid
flowchart TB
    U[Người dùng] --> FE[Vue 3 PWA · web/]
    FE --> API[FastAPI · service/]
    API --> CORE[Thư viện lõi PuzzleSAT · puzzlesat/]
    CORE --> CNF[CNF và mã hóa ràng buộc]
    CORE --> SOLVERS[DPLL · CDCL · MRV · DLX]
    CORE --> PUZZLES[Sudoku · Nonogram · Star Battle · Kakuro]
    API --> DB[(SQLite · lịch sử và thống kê)]
    LEAN[Lean 4 · hình thức hóa] -. kiểm chứng .-> CNF
```

| Thành phần | Công nghệ / thư mục | Vai trò |
|---|---|---|
| Giao diện | Vue 3, PWA — `web/` | Giao diện tương tác, có hỗ trợ ngoại tuyến |
| API | FastAPI — `service/` | Cung cấp endpoint giải, gợi ý, sinh đề, lịch sử và thống kê |
| Lõi thuật toán | Python — `puzzlesat/` | Mã hóa CNF, các bộ giải và xử lý câu đố |
| Lưu trữ | SQLite | Lịch sử giải và dữ liệu thống kê |
| Hình thức hóa | Lean 4 — `lean/` | Hình thức hóa một số tính chất của mã hóa Sinz và tính duy nhất |
| Kiểm thử/benchmark | `tests/`, `bench/` | Kiểm thử, so sánh bộ giải và đo hiệu năng |

## Các bộ giải và kỹ thuật

| Bộ giải / kỹ thuật | Mô tả |
|---|---|
| DPLL | Tìm kiếm SAT với lan truyền đơn vị và quay lui |
| CDCL | Học mệnh đề xung đột, phân tích 1UIP, VSIDS và restart Luby |
| MRV | Quay lui chọn biến/ô có ít lựa chọn còn lại |
| DLX | Dancing Links cho mô hình Exact Cover |
| CNF encoding | Pairwise AMO, Sinz AMO và bộ đếm tuần tự cho ràng buộc lực lượng |
| Inference | Unit Propagation, literal probing và suy diễn hai mức |

Các bộ giải lõi do nhóm tự triển khai. **PySAT/MiniSat 2.2 chỉ được dùng làm bộ giải đối chứng** trong kiểm thử và benchmark.

## Cài đặt

### Chạy nhanh bằng Python

Yêu cầu: Python phiên bản tương thích với các dependency trong `requirements.txt`.

```bash
# Cài dependency
python -m pip install -r requirements.txt

# Khởi chạy API và ứng dụng
uvicorn service.app:app --port 8000
```

### BẮT ĐẦU NHANH TẠI
Đường dẫn https://puzzlesat-1.onrender.com/

### Chạy bằng Docker

```bash
docker build -t puzzlesat .
docker run --rm -p 8000:8000 puzzlesat
```

### PWA trên điện thoại

Mở ứng dụng qua địa chỉ máy chủ trên trình duyệt điện thoại, sau đó chọn **Thêm vào màn hình chính**. Bộ giải Sudoku JavaScript trong `web/solver.js` có thể hoạt động ngoại tuyến. Phần native C được biên dịch tự động ở lần chạy đầu; có thể tắt bằng biến môi trường `PUZZLESAT_NO_NATIVE=1`.

## Kiểm thử và thực nghiệm

Cài dependency phát triển và chạy bộ kiểm thử:

```bash
python -m pip install -r requirements-dev.txt
pytest --cov
mypy
```

Một số benchmark chính:

```bash
python -m bench.n1_sudoku
node bench/n1_js.mjs
python -m bench.n1_nonogram
python -m bench.n2_minclues 900 3
python -m bench.profile_solvers
python -m bench.mutation puzzlesat/cnf.py tests/test_cnf_sat.py
cd lean && lake build
```

### Kết quả đã ghi nhận

Các kết quả dưới đây được trích từ README/bộ kết quả benchmark hiện có trong repository; hiệu năng phụ thuộc môi trường chạy.

| Thực nghiệm | Kết quả |
|---|---|
| Kiểm thử | 106 ca kiểm thử; độ phủ nhánh lõi và dịch vụ 97,5%; mypy strict sạch |
| Mutation testing — `cnf.py` | 92/101 đột biến được phát hiện (91%) |
| Sudoku 17 gợi ý — 49.158 đề | MRV-C giải đúng 100%; thời gian trung vị 0,13 ms, PySAT 9,0 ms |
| Sudoku JavaScript | Trung bình 0,10 ms/đề trên bộ 49.158 đề |
| Nonogram tổng hợp | 200/200 đề giải đúng |
| Nonogram khảo sát Wolter | CDCL giải đúng 23/31 đề trong giới hạn 100 giây; hiệu năng còn thấp hơn MiniSat |
| Sinh Sudoku 17 gợi ý | 11/20 lưới đạt 17 gợi ý; trung vị 310 giây trong thí nghiệm được ghi nhận |
| Tối ưu MRV | MRV thuần 125 ms → thêm Hidden Single 0,80 ms → bản C 0,018 ms (trung vị theo benchmark) |

> **Lưu ý:** Một số giao thức thực nghiệm (đặc biệt N3: ảnh Sudoku tự chụp và người chơi thử) cần nhóm hoàn tất và cập nhật kết quả thực tế trước khi xem là kết quả cuối cùng.

## Cấu trúc dự án

```text
puzzlesat/
├── puzzlesat/          # Thư viện lõi, CNF, solver và mã hóa puzzle
├── service/            # FastAPI, SQLite và API
├── web/                # Vue 3 PWA, giao diện và solver JS
├── tests/              # Kiểm thử tự động
├── bench/              # Benchmark và profiling
├── results/            # Kết quả benchmark đã lưu
├── lean/               # Mã hình thức hóa Lean 4
├── report/              # Báo cáo học phần và hình minh họa
├── data/                # Dữ liệu đầu vào và hướng dẫn nguồn dữ liệu
├── Dockerfile
├── requirements.txt
└── README.md
```

## Báo cáo học phần

PuzzleSAT được thực hiện trong khuôn khổ **Bài tập lớn Toán rời rạc — Đề tài 03**. Báo cáo LaTeX nằm trong `report/` (`main.tex` và bản PDF đã biên dịch). Thông tin nguồn dữ liệu, quy trình nộp bài và các thực nghiệm cần hoàn thành được ghi trong `data/README.md` và `docs/nop_bai/`.
### Thành viên
<div align="center">
  <table>
    <tr>
      <td align="center" width="180">
        <a href="https://github.com/25112163-sys">
          <img src="https://github.com/25112163-sys.png" width="90" height="90" alt="25112163-sys" /><br />
          <strong>25112163-sys</strong>
        </a>
      </td>
      <td align="center" width="180">
        <a href="https://github.com/25112138-dot">
          <img src="https://github.com/25112138-dot.png" width="90" height="90" alt="25112138-dot" /><br />
          <strong>25112138-dot</strong>
        </a>
      </td>
      <td align="center" width="180">
        <a href="https://github.com/biennguyencong25032007-hub">
          <img src="https://github.com/biennguyencong25032007-hub.png" width="90" height="90" alt="biennguyencong25032007-hub" /><br />
          <strong>biennguyencong25032007-hub</strong>
        </a>
      </td>
      <td align="center" width="180">
        <a href="https://github.com/HoaMaiAnh">
          <img src="https://github.com/HoaMaiAnh.png" width="90" height="90" alt="HoaMaiAnh" /><br />
          <strong>HoaMaiAnh</strong>
        </a>
      </td>
    </tr>

## Đóng góp và ghi nhận

Dự án được phát triển theo nhóm trong khuôn khổ học phần. Vui lòng tham khảo tài liệu phân công trong `docs/nop_bai/` để biết vai trò thành viên và tình trạng các hạng mục. Các thư viện và bộ dữ liệu bên ngoài được ghi nhận theo giấy phép và thông tin nguồn tương ứng trong repository.

---

<div align="center">
  <strong>PuzzleSAT</strong><br />
  <sub>Logic puzzles · SAT solving · Mathematical modeling</sub>
</div>
