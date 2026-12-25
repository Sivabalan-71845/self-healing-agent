# One-command container:  docker build -t self-healing-agent . && docker run --rm --env-file .env -v "$PWD/output:/app/output" self-healing-agent
# Live demo / review app:  docker run --rm -p 8765:8765 --env-file .env --entrypoint python self-healing-agent serve.py --host 0.0.0.0 --no-browser
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# incident bundles are mounted/copied read-only for the agent's purposes; default = run every bundle
ENTRYPOINT ["python", "run.py"]
CMD ["--all"]
