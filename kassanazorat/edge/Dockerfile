FROM python:3.11-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libsm6 libxext6 libxrender-dev && rm -rf /var/lib/apt/lists/*
COPY edge/requirements.txt /app/edge/requirements.txt
RUN pip install --no-cache-dir -r /app/edge/requirements.txt

COPY edge /app/edge
CMD ["python3", "-m", "edge.runner", "--config", "edge/config.example.yaml"]
