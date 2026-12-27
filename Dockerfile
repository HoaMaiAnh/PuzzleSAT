FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    build-essential \
    python3-dev \
 && rm -rf /var/lib/apt/lists/*

COPY . .
COPY web web

# Biên dịch sẵn phần nóng bằng C
RUN pip install --no-cache-dir .

RUN python -c "from puzzlesat import native; assert native.available()"

ENV PUZZLESAT_DB=/data/puzzlesat.db
