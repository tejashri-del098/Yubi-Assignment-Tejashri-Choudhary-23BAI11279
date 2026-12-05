FROM python:3.12.8-slim-bookworm

WORKDIR /app
COPY src ./src
COPY data ./data
ENTRYPOINT ["python", "-m", "src.cli"]
CMD ["--input", "data/sample_requests.jsonl"]
