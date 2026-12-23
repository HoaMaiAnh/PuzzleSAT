FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends gcc libgl1 libglib2.0-0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY puzzlesat puzzlesat
COPY service service
COPY web web
# biên dịch sẵn phần nóng bằng C
RUN python -c "from puzzlesat import native; assert native.available()"
ENV PUZZLESAT_DB=/data/puzzlesat.db
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "service.app:app", "--host", "0.0.0.0", "--port", "8000"]
