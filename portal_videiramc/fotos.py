"""Busca as fotos mais recentes do Instagram da igreja pela API oficial e as guarda prontas para a página.

Precisa da variável INSTAGRAM_TOKEN. Sem ela, a página usa as fotos embutidas no index.html.
"""
import hashlib
import io
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

TOKEN_INICIAL = os.environ.get("INSTAGRAM_TOKEN", "").strip()
QUANTAS = int(os.environ.get("INSTAGRAM_FOTOS", "12"))
API = "https://graph.instagram.com"
CAMPOS = "id,media_type,media_url,permalink,children{media_type,media_url}"
INTERVALO = 30 * 60            # segundos entre consultas ao Instagram
ESPERA_ERRO = 5 * 60
RENOVAR_A_CADA = 7 * 86400     # o token vale 60 dias; renovado toda semana, não vence
LADO_MAX = 1000                # reduz as fotos para não pesar no Wi-Fi
# Guarda o token renovado. No deploy, precisa de um volume para sobreviver às atualizações.
ARQUIVO = Path(os.environ.get("PASTA_DADOS", Path(__file__).resolve().parent / "dados")) / "instagram.json"

_lista, _imagens = [], {}


def _json(caminho, **parametros):
    with urllib.request.urlopen(f"{API}/{caminho}?{urllib.parse.urlencode(parametros)}", timeout=20) as r:
        return json.load(r)


def _marca():
    """Identifica o token da variável sem gravá-lo: se ele for trocado no deploy, o arquivo antigo é ignorado."""
    return hashlib.sha256(TOKEN_INICIAL.encode()).hexdigest()


def _guardar(token, tentativa):
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    novo = ARQUIVO.with_suffix(".tmp")
    with os.fdopen(os.open(novo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({"origem": _marca(), "token": token, "renovar_em": tentativa}, f)
    novo.replace(ARQUIVO)


def _token():
    """Token em uso, renovado quando chega a hora."""
    token, renovar_em = TOKEN_INICIAL, 0
    try:
        salvo = json.loads(ARQUIVO.read_text())
        if salvo["origem"] == _marca():
            token, renovar_em = salvo["token"], salvo["renovar_em"]
    except (OSError, ValueError, KeyError):
        pass
    if time.time() < renovar_em:
        return token
    try:
        # Só pede a renovação se der para guardar o resultado
        _guardar(token, time.time() + 86400)
        token = _json("refresh_access_token", grant_type="ig_refresh_token", access_token=token)["access_token"]
        _guardar(token, time.time() + RENOVAR_A_CADA)
    except (OSError, ValueError, KeyError) as erro:
        # Token com menos de 24 h ainda não pode ser renovado: tenta de novo amanhã
        print(f"Instagram: token não renovado agora ({_resumo(erro)})", flush=True)
    return token


def _resumo(erro):
    """Descrição do erro sem endereço, que contém o token."""
    return f"HTTP {erro.code}" if isinstance(erro, urllib.error.HTTPError) else type(erro).__name__


def _foto(post):
    """Endereço da foto do post. Vídeo fica de fora; em álbum, vale a primeira foto."""
    if post.get("media_type") == "CAROUSEL_ALBUM":
        post = next((f for f in post.get("children", {}).get("data", []) if f.get("media_type") == "IMAGE"), {})
    return post.get("media_url") if post.get("media_type") == "IMAGE" else None


def _baixar(endereco):
    if not endereco.startswith("https://"):
        raise ValueError("endereço inesperado")
    with urllib.request.urlopen(endereco, timeout=20) as r:
        foto = Image.open(io.BytesIO(r.read(20_000_000))).convert("RGB")
    foto.thumbnail((LADO_MAX, LADO_MAX))
    saida = io.BytesIO()
    foto.save(saida, "JPEG", quality=80, progressive=True)
    return saida.getvalue()


def atualizar():
    """Uma leitura completa. Só troca as fotos no ar quando todas estiverem baixadas."""
    global _lista, _imagens
    token, posts, depois = _token(), [], {}
    for _ in range(4):  # quem posta muito vídeo pode precisar de mais de uma página
        pagina = _json("v26.0/me/media", fields=CAMPOS, limit=50, access_token=token, **depois)
        posts += [p for p in pagina.get("data", []) if _foto(p)]
        cursor = pagina.get("paging", {}).get("cursors", {}).get("after")
        if len(posts) >= QUANTAS or not cursor or not pagina.get("paging", {}).get("next"):
            break
        depois = {"after": cursor}
    posts = posts[:QUANTAS]
    imagens = {p["id"]: _imagens.get(p["id"]) or _baixar(_foto(p)) for p in posts}
    _imagens = imagens
    _lista = [{"foto": f"api/fotos/{p['id']}.jpg", "link": p.get("permalink", "")} for p in posts]


def _repetir():
    while True:
        try:
            atualizar()
            espera = INTERVALO
        except Exception as erro:  # qualquer falha mantém as últimas fotos no ar
            print(f"Instagram: não deu para buscar as fotos ({_resumo(erro)})", flush=True)
            espera = ESPERA_ERRO
        time.sleep(espera)


def iniciar():
    if TOKEN_INICIAL:
        threading.Thread(target=_repetir, daemon=True).start()
    else:
        print("Instagram: sem INSTAGRAM_TOKEN, a página usa as fotos embutidas", flush=True)


def lista():
    return _lista


def imagem(id_foto):
    return _imagens.get(id_foto)
