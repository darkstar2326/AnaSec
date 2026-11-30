FROM python:3.12-slim

# Docker CLI only (talks to the host daemon via the mounted socket) —
# the backend never runs containers itself, it shells out to `docker run`.
RUN apt-get update && apt-get install -y --no-install-recommends \
        docker.io \
        git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
