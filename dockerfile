FROM python:3.13-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt
RUN pip install --no-cache-dir --no-deps --prefix=/install -e .
RUN pip install --no-cache-dir pybind11
RUN cmake -S . -B build && cmake --build build -j \
    && cp build/koapblick_core.so /app/koapblick_core.so

FROM python:3.13-slim

WORKDIR /app
COPY --from=builder /install /usr/local
COPY --from=builder /app /app

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
