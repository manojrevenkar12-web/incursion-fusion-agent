FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY config ./config
RUN pip install --no-cache-dir -e ".[mcp]" && useradd -u 10001 fusion
USER 10001
ENV FUSION_CONFIG=/app/config
EXPOSE 8810
CMD ["python", "-c", "import uvicorn; from fusion.cli import _app; uvicorn.run(_app(), host='0.0.0.0', port=8810)"]
