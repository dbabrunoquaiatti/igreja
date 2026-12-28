"""Serve o portal e informa à página o nome do Wi-Fi (SSID).

No computador: python servidor.py  (ou dois cliques em iniciar.bat)
No deploy: Dockerfile, com o nome da rede na variável WIFI_NOME.
Só usa a biblioteca padrão do Python.
"""
import json
import os
import re
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# 127.0.0.1 atende só este computador. O Dockerfile troca para 0.0.0.0:8080.
ENDERECO = os.environ.get("HOST", "127.0.0.1")
PORTA = int(os.environ.get("PORT", "8090"))
# Num contêiner não há Wi-Fi para ler: vale o nome informado aqui.
WIFI_NOME = os.environ.get("WIFI_NOME", "").strip()
PASTA = Path(__file__).resolve().parent
# Só as páginas são públicas; o resto da pasta não é servido.
PAGINAS = {"/", "/index.html", "/em-breve.html"}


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
        if self.path.split("?")[0] != "/api/wifi":
            return super().do_GET()
        corpo = json.dumps({"ssid": ler_ssid()}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)


if __name__ == "__main__":
    print(f"Portal aberto em http://localhost:{PORTA}  (Ctrl+C para encerrar)", flush=True)
    try:
        ThreadingHTTPServer((ENDERECO, PORTA), partial(Portal, directory=str(PASTA))).serve_forever()
    except KeyboardInterrupt:
        pass
