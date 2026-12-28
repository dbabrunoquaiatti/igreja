FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8080
# Configure no deploy:
#   WIFI_NOME → nome da rede Wi-Fi que aparece na barra de velocidade

WORKDIR /app

COPY servidor.py index.html em-breve.html ./

RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=60s --timeout=5s --start-period=5s \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/em-breve.html', timeout=4)"]

# O servidor encerra com SIGINT (Ctrl+C)
STOPSIGNAL SIGINT
CMD ["python", "servidor.py"]
