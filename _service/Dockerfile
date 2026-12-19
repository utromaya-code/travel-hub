FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir 'fastapi==0.141.1' 'pydantic==2.13.4' 'uvicorn==0.52.1' \
 && groupadd -g 10001 inbox && useradd --no-create-home --uid 10001 --gid 10001 inbox \
 && install -d -o inbox -g inbox -m 0700 /data
COPY app.py .
USER 10001:10001
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
