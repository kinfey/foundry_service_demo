FROM python:3.12-slim
WORKDIR /app
COPY hosted_agent/requirements.txt hosted_agent/requirements.txt
RUN pip install --no-cache-dir -r hosted_agent/requirements.txt
COPY common common
COPY hosted_agent hosted_agent
EXPOSE 8089
# MCD_MCP_KEY and the Foundry identity are injected at runtime, never baked into the image.
CMD ["python", "hosted_agent/server.py"]
