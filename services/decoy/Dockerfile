# Decoy router. ISOLATED: built from the repo root but copies ONLY the decoy and honey-token code. No .env, no
# database URL, no Redis URL, no keys. Run it only through deploy/decoy/docker-compose.yml (its own internal network).
#   docker build -f services/decoy/Dockerfile -t qcertchain-decoy .
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir fastapi==0.115.6 "uvicorn==0.34.0"
WORKDIR /app
COPY services/__init__.py services/__init__.py
COPY services/decoy/__init__.py services/decoy/events.py services/decoy/app.py services/decoy/
COPY services/honeytoken/__init__.py services/honeytoken/
RUN useradd --uid 10001 --no-create-home decoy
USER 10001
EXPOSE 8080
CMD ["uvicorn", "services.decoy.app:app", "--host", "0.0.0.0", "--port", "8080", "--no-server-header", "--no-access-log"]
