# Pods + lõi gợi ý học phần BK_uni (pipeline/planner, CP-SAT). Build từ thư mục BK_uni:
#   docker build -t pods .
#   docker run --rm -p 8765:8765 pods
# Cấu hình bằng biến môi trường, xem Pods/backend/pods/settings.py.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/pipeline:/app/Pods/backend \
    PORT=8765

WORKDIR /app

COPY Pods/backend/requirements.txt /tmp/pods-requirements.txt
# Lõi: ortools (CP-SAT), clingo (cli.py import sẵn adapter ASP), pymupdf + openpyxl (đọc PDF/Excel myBK).
RUN pip install -r /tmp/pods-requirements.txt "clingo>=5.7" "pymupdf>=1.24.3" "openpyxl>=3.1"

COPY pipeline/ /app/pipeline/
COPY Pods/ /app/Pods/

# Không chạy bằng root.
RUN useradd --create-home --uid 10001 pods && chown -R pods /app
USER pods

WORKDIR /app/Pods/backend
EXPOSE 8765
# Một worker: phiên đăng nhập đang giữ trong RAM (local_web.Sessions).
CMD uvicorn pods.local_web:app --host 0.0.0.0 --port ${PORT} --no-access-log \
    --proxy-headers --forwarded-allow-ips="*"
