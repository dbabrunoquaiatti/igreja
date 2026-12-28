FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8080
# Configure no deploy:
#   WIFI_NOME → nome da rede Wi-Fi que aparece na barra de velocidade
#   INSTAGRAM_TOKEN → token da API do Instagram, para as fotos do slide
#   GREX_TOKEN → token do integrador, para a página de Eventos
#   AGENDA_ID → outra agenda pública do Google (opcional)
#   AGENDA_OCULTAR → palavras que escondem eventos, como "niver,reunião" (opcional)

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY servidor.py agenda.py fotos.py grex.py index.html agenda.html eventos.html ./

RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser \
    && mkdir dados && chown appuser:appuser dados

# Guarda o token renovado do Instagram: monte um volume aqui no deploy
VOLUME ["/app/dados"]

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=60s --timeout=5s --start-period=5s \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/eventos.html', timeout=4)"]

# O servidor encerra com SIGINT (Ctrl+C)
STOPSIGNAL SIGINT
CMD ["python", "servidor.py"]
