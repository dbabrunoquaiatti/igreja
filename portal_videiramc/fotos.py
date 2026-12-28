"""Busca as últimas fotos do Instagram da igreja e as guarda prontas para a página.

Lê a página pública de incorporação do perfil (a mesma do botão "Incorporar" do Instagram), sem token e
sem login. Não é uma API: se o Instagram recusar ou mudar o formato, ficam as últimas fotos lidas ou,
sem nenhuma, as embutidas no index.html.
"""
import io
import json
import re
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from PIL import Image

PERFIL = "igrejavideira.mc"
QUANTAS = 4                    # a página do Instagram traz só as 6 últimas publicações, contando os vídeos
INTERVALO = 6 * 3600           # segundos entre consultas; poucas, para o Instagram não bloquear
ESPERA_ERRO = 3600
LADO_MAX = 1000                # reduz as fotos para não pesar no Wi-Fi

_lista, _imagens = [], {}


def _abrir(endereco, limite):
    pedido = urllib.request.Request(endereco, headers={"User-Agent": "Mozilla/5.0 (compatible; portal-wifi)"})
    with urllib.request.urlopen(pedido, timeout=20) as r:
        return r.read(limite)


def interpretar(html):
    """Fotos da página, da mais nova para a mais antiga. Vídeo fica de fora, até dentro de álbum.

    Primeiro entra uma foto de cada publicação; se faltar, completa com as outras fotos dos álbuns.
    """
    achado = re.search(r'"contextJSON":("(?:[^"\\]|\\.)*")', html)
    if not achado:
        raise ValueError("a resposta veio sem as publicações")
    posts = [m["shortcode_media"] for m in json.loads(json.loads(achado[1]))["context"]["graphql_media"]]
    posts.sort(key=lambda p: p["taken_at_timestamp"], reverse=True)
    fotos = []
    for ordem, post in enumerate(posts):
        album = (post.get("edge_sidecar_to_children") or {}).get("edges")
        itens = [filho["node"] for filho in album] if album else [post]
        imagens = [i for i in itens if i["__typename"] == "GraphImage"]
        fotos += [(vez, ordem, {"id": str(int(i["id"])), "codigo": post["shortcode"], "endereco": i["display_url"]})
                  for vez, i in enumerate(imagens)]
    fotos.sort(key=lambda f: f[:2])
    return [f[2] for f in fotos[:QUANTAS]]


def _baixar(endereco):
    partes = urlsplit(endereco)
    if partes.scheme != "https" or not (partes.hostname or "").endswith((".cdninstagram.com", ".fbcdn.net")):
        raise ValueError("endereço de foto inesperado")
    foto = Image.open(io.BytesIO(_abrir(endereco, 20_000_000))).convert("RGB")
    foto.thumbnail((LADO_MAX, LADO_MAX))
    saida = io.BytesIO()
    foto.save(saida, "JPEG", quality=80, progressive=True)
    return saida.getvalue()


def atualizar():
    """Uma leitura completa. Só troca as fotos no ar quando todas estiverem baixadas."""
    global _lista, _imagens
    posts = interpretar(_abrir(f"https://www.instagram.com/{PERFIL}/embed/", 5_000_000).decode("utf-8", "replace"))
    if not posts:
        raise ValueError("nenhuma foto nas últimas publicações")
    _imagens = {p["id"]: _imagens.get(p["id"]) or _baixar(p["endereco"]) for p in posts}
    _lista = [{"foto": f"api/fotos/{p['id']}.jpg", "link": f"https://www.instagram.com/p/{p['codigo']}/"} for p in posts]


def _repetir():
    while True:
        try:
            atualizar()
            print(f"Instagram: {len(_lista)} fotos atualizadas", flush=True)
            espera = INTERVALO
        except Exception as erro:  # qualquer falha mantém as últimas fotos no ar
            motivo = f"HTTP {erro.code}" if isinstance(erro, urllib.error.HTTPError) else f"{type(erro).__name__}: {erro}"
            print(f"Instagram: não deu para buscar as fotos ({motivo})", flush=True)
            espera = ESPERA_ERRO
        time.sleep(espera)


def iniciar():
    threading.Thread(target=_repetir, daemon=True).start()


def lista():
    return _lista


def imagem(id_foto):
    return _imagens.get(id_foto)
