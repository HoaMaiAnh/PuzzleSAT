"""Nhận dạng lưới Sudoku từ ảnh chụp (F2). Không thuộc lõi thuật toán của đề (R1), dùng OpenCV.

Quy trình:

1. ảnh xám → làm mờ Gauss → ngưỡng thích nghi (đảo màu);
2. tìm đường viền lớn nhất xấp xỉ được bằng tứ giác (khung lưới);
3. hiệu chỉnh phối cảnh: phép biến đổi xạ ảnh đưa bốn góc về hình vuông ``S × S``;
4. cắt từng ô, bỏ viền, lấy thành phần liên thông lớn nhất gần tâm; ô trống nếu quá nhỏ;
5. chuẩn hóa chữ số về ``20 × 20`` và phân loại bằng k láng giềng gần nhất (k-NN, tự cài bằng
   numpy) trên tập mẫu sinh từ phông chữ có sẵn (``python -m puzzlesat.vision train``).

Người dùng luôn xác nhận/sửa lưới trước khi giải (giao diện).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

MODEL = Path(__file__).with_name("data") / "digits_knn.npz"
FONT_DIRS = ["/usr/share/fonts", "/usr/local/share/fonts", "/Library/Fonts", "C:/Windows/Fonts"]
FONT_NAMES = [
    "DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSerif.ttf", "LiberationSans-Regular.ttf",
    "LiberationSans-Bold.ttf", "LiberationSerif-Regular.ttf", "FreeSans.ttf", "FreeSansBold.ttf",
    "FreeSerif.ttf", "Carlito-Regular.ttf", "Caladea-Regular.ttf", "Inter-Regular.otf",
    "Inter-Bold.otf", "Loma.otf", "Arial.ttf", "arial.ttf", "times.ttf",
]
SIDE = 20


class VisionError(ValueError):
    pass


def _cv() -> Any:
    try:
        import cv2
    except ImportError as e:  # pragma: no cover
        raise VisionError("cần cài opencv-python-headless") from e
    return cv2


@dataclass
class Recognition:
    grid: list[list[int]]
    confidence: list[list[float]]
    corners: list[list[float]]


# ----------------------------------------------------------------------- phân loại chữ số


def normalize_digit(patch: np.ndarray) -> np.ndarray:
    """Ảnh nhị phân (chữ trắng) → vectơ 400 chiều: căn giữa theo khung bao, giữ tỉ lệ."""
    cv2 = _cv()
    ys, xs = np.nonzero(patch)
    if len(xs) == 0:
        return np.zeros(SIDE * SIDE, np.float32)
    crop = patch[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    h, w = crop.shape
    scale = (SIDE - 4) / max(h, w)
    nh, nw = max(1, round(h * scale)), max(1, round(w * scale))
    small = cv2.resize(crop.astype(np.uint8) * 255, (nw, nh), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((SIDE, SIDE), np.float32)
    y0, x0 = (SIDE - nh) // 2, (SIDE - nw) // 2
    canvas[y0: y0 + nh, x0: x0 + nw] = small / 255.0
    v = canvas.ravel()
    n = float(np.linalg.norm(v))
    return v / n if n else v


class KNN:
    def __init__(self, X: np.ndarray, y: np.ndarray, k: int = 3) -> None:
        self.X = X.astype(np.float32)
        self.y = y.astype(np.int64)
        self.k = k

    def predict(self, v: np.ndarray) -> tuple[int, float]:
        d = ((self.X - v) ** 2).sum(axis=1)
        idx = np.argpartition(d, self.k)[: self.k]
        votes = np.bincount(self.y[idx], minlength=10)
        lab = int(votes.argmax())
        return lab, float(votes[lab]) / self.k

    @classmethod
    def load(cls, path: Path = MODEL) -> KNN:
        if not path.exists():
            train(path)
        data = np.load(path)
        return cls(data["X"].astype(np.float32) / 255.0 * data["scale"], data["y"])


def find_fonts() -> list[str]:
    out = []
    for name in FONT_NAMES:
        for d in FONT_DIRS:
            hits = list(Path(d).rglob(name)) if Path(d).exists() else []
            if hits:
                out.append(str(hits[0]))
                break
    return out


def render_digit(d: int, font: str, size: int, rng: random.Random) -> np.ndarray:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("L", (64, 64), 0)
    f = ImageFont.truetype(font, size)
    draw = ImageDraw.Draw(img)
    draw.text((32 + rng.randint(-3, 3), 32 + rng.randint(-3, 3)), str(d), fill=255, font=f, anchor="mm")
    img = img.rotate(rng.uniform(-8, 8), resample=Image.Resampling.BILINEAR)
    arr = np.asarray(img)
    return arr > 100


def train(path: Path = MODEL, per_font: int = 12, seed: int = 0) -> int:
    """Sinh tập mẫu chữ số in từ phông chữ có sẵn và lưu mô hình k-NN (ảnh ``uint8``)."""
    rng = random.Random(seed)
    fonts = find_fonts()
    if not fonts:  # pragma: no cover
        raise VisionError("không tìm thấy phông chữ để huấn luyện")
    X, y = [], []
    for font in fonts:
        for d in range(1, 10):
            for _ in range(per_font):
                X.append(normalize_digit(render_digit(d, font, rng.randint(30, 48), rng)))
                y.append(d)
    Xa = np.array(X, np.float32)
    scale = float(Xa.max()) or 1.0
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, X=np.round(Xa / scale * 255).astype(np.uint8), y=np.array(y, np.uint8),
                        scale=np.float32(scale))
    return len(y)


# ----------------------------------------------------------------------- tìm lưới


def _order(pts: np.ndarray) -> np.ndarray:
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]], np.float32)


def find_grid(gray: np.ndarray, min_frac: float = 0.1, max_frac: float = 1.01) -> np.ndarray:
    cv2 = _cv()
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    th = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 5)
    contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    total = gray.shape[0] * gray.shape[1]
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        a = cv2.contourArea(c)
        if a > max_frac * total:
            continue
        if a < min_frac * total:
            break
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            q = _order(approx.reshape(4, 2).astype(np.float32))
            sides = [float(np.linalg.norm(q[i] - q[(i + 1) % 4])) for i in range(4)]
            if max(sides) <= 1.8 * min(sides):
                return q
    raise VisionError("không tìm thấy khung lưới trong ảnh")


def recognize(image: bytes | np.ndarray, size: int = 9, knn: KNN | None = None) -> Recognition:
    cv2 = _cv()
    if isinstance(image, bytes):
        arr = np.frombuffer(image, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise VisionError("không đọc được ảnh")
    else:
        img = image
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    h0 = max(gray.shape)
    if h0 > 1200:
        f = 1200 / h0
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    corners = find_grid(gray)
    cell = 40
    S = cell * size
    square = np.array([[0, 0], [S, 0], [S, S], [0, S]], np.float32)
    M = cv2.getPerspectiveTransform(corners, square)
    warp = cv2.warpPerspective(gray, M, (S, S))
    # khung tìm được có thể là mép tờ giấy: thử tìm khung lưới bên trong và ghép hai phép biến đổi
    # khung vừa tìm có thể là mép tờ giấy: tìm khung lưới nằm hẳn bên trong (góc cách mép ≥ 2 %)
    inner: np.ndarray | None
    try:
        inner = find_grid(warp[2:-2, 2:-2], min_frac=0.3, max_frac=0.9) + 2
        if inner.min() < 0.02 * S or inner.max() > 0.98 * S:
            inner = None
    except VisionError:
        inner = None
    if inner is not None:
        back = cv2.perspectiveTransform(inner.reshape(1, 4, 2), np.linalg.inv(M)).reshape(4, 2)
        corners = back.astype(np.float32)
        M = cv2.getPerspectiveTransform(corners, square)
        warp = cv2.warpPerspective(gray, M, (S, S))
    th = cv2.adaptiveThreshold(warp, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 21, 8)
    knn = knn or KNN.load()
    grid = [[0] * size for _ in range(size)]
    conf = [[1.0] * size for _ in range(size)]
    m = int(cell * 0.14)
    for r in range(size):
        for c in range(size):
            patch = th[r * cell + m: (r + 1) * cell - m, c * cell + m: (c + 1) * cell - m]
            n, lab, stats, cent = cv2.connectedComponentsWithStats(patch, connectivity=8)
            best, best_area = 0, 0
            ph, pw = patch.shape
            for i in range(1, n):
                x, y, w, h, area = stats[i]
                cx, cy = cent[i]
                if abs(cx - pw / 2) > pw * 0.3 or abs(cy - ph / 2) > ph * 0.3:
                    continue
                if h < ph * 0.35:
                    continue
                if area > best_area:
                    best, best_area = i, area
            if best == 0 or best_area < 0.03 * ph * pw:
                continue
            d, p = knn.predict(normalize_digit(lab == best))
            grid[r][c] = d
            conf[r][c] = p
    return Recognition(grid, conf, corners.tolist())


# ----------------------------------------------------------------------- ảnh tổng hợp (kiểm thử)


def synth_photo(grid: list[list[int]], seed: int = 0, font: str | None = None) -> np.ndarray:
    """Ảnh "chụp" tổng hợp của một lưới: phông ngẫu nhiên, phối cảnh, xoay, nhiễu, đổ bóng."""
    from PIL import Image, ImageDraw, ImageFont

    cv2 = _cv()
    rng = random.Random(seed)
    size = len(grid)
    cell = 48
    S = cell * size
    pad = 30
    img = Image.new("L", (S + 2 * pad, S + 2 * pad), 255)
    draw = ImageDraw.Draw(img)
    fonts = find_fonts()
    fnt = ImageFont.truetype(font or rng.choice(fonts), int(cell * rng.uniform(0.55, 0.75)))
    n = int(round(size ** 0.5))
    for i in range(size + 1):
        w = 4 if i % n == 0 else 1
        draw.line([(pad, pad + i * cell), (pad + S, pad + i * cell)], fill=0, width=w)
        draw.line([(pad + i * cell, pad), (pad + i * cell, pad + S)], fill=0, width=w)
    for r in range(size):
        for c in range(size):
            if grid[r][c]:
                draw.text((pad + c * cell + cell / 2, pad + r * cell + cell / 2), str(grid[r][c]),
                          fill=rng.randint(0, 60), font=fnt, anchor="mm")
    a = np.asarray(img).astype(np.float32)
    W = 640
    canvas = np.full((W, W), rng.uniform(120, 220), np.float32)
    src = np.array([[0, 0], [a.shape[1], 0], [a.shape[1], a.shape[0]], [0, a.shape[0]]], np.float32)
    base = np.array([[80, 80], [560, 80], [560, 560], [80, 560]], np.float32)
    jitter = np.array([[rng.uniform(-45, 45), rng.uniform(-45, 45)] for _ in range(4)], np.float32)
    M = cv2.getPerspectiveTransform(src, base + jitter)
    warped = cv2.warpPerspective(a, M, (W, W), borderValue=-1)
    out = np.where(warped >= 0, warped, canvas)
    yy, xx = np.mgrid[0:W, 0:W]
    shade = 1.0 - rng.uniform(0, 0.35) * (xx * rng.uniform(0, 1) + yy * rng.uniform(0, 1)) / (2 * W)
    out = out * shade + np.random.default_rng(seed).normal(0, rng.uniform(2, 10), (W, W))
    res: np.ndarray = cv2.GaussianBlur(np.clip(out, 0, 255).astype(np.uint8), (3, 3), rng.uniform(0.3, 1.2))
    return res


if __name__ == "__main__":  # pragma: no cover
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "train":
        print("số mẫu:", train())
