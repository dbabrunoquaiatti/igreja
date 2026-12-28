"""Serve o portal e os dados das páginas: agenda, eventos e fotos.

No computador: python servidor.py  (ou dois cliques em iniciar.bat)
No deploy: Dockerfile.
A agenda e as fotos precisam das bibliotecas do requirements.txt.
"""
import json
import os
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import capas
import fotos
import grex
import manuais
from agenda import ler_agenda

# 127.0.0.1 atende só este computador. O Dockerfile troca para 0.0.0.0:8080.
ENDERECO = os.environ.get("HOST", "127.0.0.1")
PORTA = int(os.environ.get("PORT", "8090"))
PASTA = Path(__file__).resolve().parent
# Só as páginas são públicas; o resto da pasta não é servido.
PAGINAS = {"/", "/index.html", "/agenda.html", "/eventos.html", "/pastores.html"}


class Portal(SimpleHTTPRequestHandler):
    timeout = 30  # solta conexões paradas

    def send_head(self):
        if self.path.split("?")[0] not in PAGINAS:
            self.send_error(404)
            return None
        return super().send_head()

    def do_GET(self):
        rota = self.path.split("?")[0]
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
        manual = re.fullmatch(r"/api/eventos/([a-z][a-z0-9-]*)\.jpg", rota)
        if manual:
            return self.responder_foto(capas.IMAGENS.get(manual.group(1)))
        retrato = re.fullmatch(r"/api/pastores/(\d+-[0-9a-f]{10})\.jpg", rota)
        if retrato:
            return self.responder_foto(grex.retrato(retrato.group(1)))
        if rota == "/api/pastores":
            return self.responder({"pastores": grex.ler_pastores()})
        if rota == "/api/eventos":
            return self.responder({"eventos": manuais.juntar(grex.ler_eventos()), "situacao": grex.situacao})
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
