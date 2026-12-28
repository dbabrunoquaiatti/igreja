"""Serve o portal e informa à página o nome do Wi-Fi (SSID).

No computador: python servidor.py  (ou dois cliques em iniciar.bat)
No deploy: Dockerfile, com o nome da rede na variável WIFI_NOME.
A agenda e as fotos precisam das bibliotecas do requirements.txt.
"""
import json
import os
import re
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import fotos
import grex
from agenda import ler_agenda

# 127.0.0.1 atende só este computador. O Dockerfile troca para 0.0.0.0:8080.
ENDERECO = os.environ.get("HOST", "127.0.0.1")
PORTA = int(os.environ.get("PORT", "8090"))
# Num contêiner não há Wi-Fi para ler: vale o nome informado aqui.
WIFI_NOME = os.environ.get("WIFI_NOME", "").strip()
PASTA = Path(__file__).resolve().parent
# Só as páginas são públicas; o resto da pasta não é servido.
PAGINAS = {"/", "/index.html", "/agenda.html", "/eventos.html"}


def extrair_ssid(texto):
    # "SSID : nome". A linha do BSSID não casa, porque não começa com SSID.
    achado = re.search(r"^[ \t]*SSID[ \t]*:[ \t]*(\S.*?)[ \t\r]*$", texto, re.MULTILINE)
    return achado.group(1) if achado else None


def ler_ssid():
    """WIFI_NOME, se definido; senão, a rede em que este Windows está conectado, ou None."""
    if WIFI_NOME:
        return WIFI_NOME
    try:
        saida = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True, timeout=5, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        try:
            texto = saida.decode("utf-8")
        except UnicodeDecodeError:
            texto = saida.decode("oem", errors="replace")
        return extrair_ssid(texto)
    except (OSError, subprocess.SubprocessError, LookupError):
        return None


class Portal(SimpleHTTPRequestHandler):
    timeout = 30  # solta conexões paradas

    def send_head(self):
        if self.path.split("?")[0] not in PAGINAS:
            self.send_error(404)
            return None
        return super().send_head()

    def do_GET(self):
        rota = self.path.split("?")[0]
        if rota == "/api/wifi":
            return self.responder({"ssid": ler_ssid()})
        if rota == "/api/agenda":
            eventos = ler_agenda()
            return self.responder({"eventos": eventos}, 200 if eventos is not None else 502)
        if rota == "/api/fotos":
            return self.responder({"fotos": fotos.lista()})
        foto = re.fullmatch(r"/api/fotos/(\d+)\.jpg", rota)
        if foto:
            return self.responder_foto(fotos.imagem(foto.group(1)))
        capa = re.fullmatch(r"/api/eventos/(\d+-[0-9a-f]{10})\.jpg", rota)
        if capa:
            return self.responder_foto(grex.capa(capa.group(1)))
        if rota == "/api/eventos":
            return self.responder({"eventos": grex.ler_eventos(), "situacao": grex.situacao})
        return super().do_GET()

    def responder_foto(self, corpo):
        if not corpo:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def responder(self, dados, codigo=200):
        corpo = json.dumps(dados).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)


if __name__ == "__main__":
    print(f"Portal aberto em http://localhost:{PORTA}  (Ctrl+C para encerrar)", flush=True)
    fotos.iniciar()
    try:
        ThreadingHTTPServer((ENDERECO, PORTA), partial(Portal, directory=str(PASTA))).serve_forever()
    except KeyboardInterrupt:
        pass
