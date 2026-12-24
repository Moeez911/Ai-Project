FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt "gunicorn>=23,<27"
COPY . .
EXPOSE 5000
# One worker, because a crawl runs in a thread inside it. The threads let it serve
# many people at once. The long timeout is for Re-index.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "--timeout", "300", "run:app"]
