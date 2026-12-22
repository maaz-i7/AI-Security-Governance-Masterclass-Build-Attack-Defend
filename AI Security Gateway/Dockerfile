# Container image for the AI Security Gateway (Delta Lab 6).
#
# The gateway is a Streamlit app that talks to a local Ollama instance running
# on the host. This image packages only the app; Ollama stays on the host and is
# reached via host.docker.internal (see docker-compose.yml).

FROM python:3.12-slim

# Keep Python output unbuffered and skip .pyc files for cleaner container logs.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so the layer is cached when only source changes.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application source.
COPY . .

# Streamlit's default port.
EXPOSE 8501

# Fail the container health check if the Streamlit server stops responding.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

# Bind to 0.0.0.0 so the app is reachable from outside the container.
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
