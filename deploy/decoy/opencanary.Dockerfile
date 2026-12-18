# OpenCanary 0.9.10 (Thinkst, open source) in its own container, unprivileged, high ports only.
# We read its JSON log; we do not implement any honeypot protocol ourselves.
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir opencanary==0.9.10
RUN useradd --uid 10001 --create-home canary
USER 10001
WORKDIR /home/canary
# the opencanaryd launcher needs sudo when not root; this is its --dev command, run unprivileged with the pid file in
# /tmp (the only writable path)
CMD ["twistd", "-noy", "/usr/local/bin/opencanary.tac", "--pidfile", "/tmp/opencanaryd.pid", "--rundir", "/tmp"]
