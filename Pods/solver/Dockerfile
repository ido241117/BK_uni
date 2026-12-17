FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8766
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 solver
COPY planner/ planner/
COPY instances/ instances/
COPY evaluation/ evaluation/
COPY main.py worker.py greedy.py ./
USER solver
EXPOSE 8766
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port $PORT"]
