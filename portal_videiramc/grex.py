"""Lê os eventos do Grex pelo integrador e entrega à página só o que é público.

Precisa da variável GREX_TOKEN. A resposta do integrador traz arrecadação, inscritos e nomes de
responsáveis: nada disso sai daqui, porque _publico() monta cada evento campo a campo.
"""
import base64
import hashlib
import io
import json
import os
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image

ENDERECO = "https://videiramc.qbdigital.com.br/webhook/grex-eventos?status=ativos"
TOKEN = os.environ.get("GREX_TOKEN", "").strip()
FUSO = ZoneInfo("America/Sao_Paulo")
VALIDADE = 600      # segundos entre consultas, somando todos os visitantes (o Grex muda a cada 6 horas)
ESPERA_ERRO = 60
CAPA_MAX = 1000     # reduz as capas para não pesar no Wi-Fi

_trava = threading.Lock()
_eventos, _capas, _proxima = [], {}, 0.0
situacao = "ainda não consultado" if TOKEN else "falta a variável GREX_TOKEN no servidor"
if not TOKEN:
    print(f"Grex: {situacao}", flush=True)


def _data(valor):
    if not valor:
        return None
    d = datetime.fromisoformat(valor)
    return d.astimezone(FUSO) if d.tzinfo else d.replace(tzinfo=FUSO)


def _texto(valor):
    return str(valor or "").strip()


def _valores(lista, agora):
    """Preços que ainda valem, prontos para mostrar: "Pix: R$ 150,00"."""
    textos = []
    for v in lista or []:
        inicio, fim = _data(v.get("inicio")), _data(v.get("fim"))
        if v.get("valor") is None or (fim and fim < agora):
            continue
        valor = float(v["valor"])
        texto = "Gratuito" if valor == 0 else "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))
        if valor and _texto(v.get("forma_descricao")):
            texto = f"{_texto(v['forma_descricao'])}: {texto}"
        if valor and int(v.get("parcelas") or 1) > 1:
            texto += f" em até {int(v['parcelas'])}x"
        if inicio and inicio > agora:
            texto += f" a partir de {inicio:%d/%m}"
        if texto not in textos:
            textos.append(texto)
    return textos


def _capa(e, capas):
    """Guarda a capa reduzida e devolve o endereço dela. Horizontal, senão vertical, senão nenhuma."""
    b64 = e.get("capa_base64") or e.get("capa_mobile_base64")
    if not b64:
        return ""
    nome = f"{int(e['id_grex'])}-{hashlib.sha256(b64.encode()).hexdigest()[:10]}"
    if nome not in _capas:
        try:
            foto = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
            foto.thumbnail((CAPA_MAX, CAPA_MAX))
            saida = io.BytesIO()
            foto.save(saida, "JPEG", quality=80, progressive=True)
        except (OSError, ValueError):
            return ""
        capas[nome] = saida.getvalue()
    else:
        capas[nome] = _capas[nome]
    return f"api/eventos/{nome}.jpg"


def _publico(e, agora, capas):
    inicio, fim, prazo = _data(e.get("inicio")), _data(e.get("fim")), _data(e.get("prazo_inscricao"))
    cidade = "/".join(p for p in (_texto(e.get("cidade")), _texto(e.get("uf"))) if p)
    endereco, link = _texto(e.get("endereco")), _texto(e.get("link_inscricao"))
    encerrada = bool(prazo and prazo < agora)
    return {
        "titulo": _texto(e.get("nome")) or "Evento",
        "tipo": _texto(e.get("tipo_descricao")),
        "andamento": e.get("status") == "inProgress",
        "inicio": inicio.strftime("%Y-%m-%dT%H:%M") if inicio else "",
        "fim": fim.strftime("%Y-%m-%dT%H:%M") if fim else "",
        "local": endereco if cidade.split("/")[0].lower() in endereco.lower() else ", ".join(p for p in (endereco, cidade) if p),
        "descricao": _texto(e.get("descricao")),
        "valores": _valores(e.get("valores"), agora),
        "prazo": prazo.strftime("%Y-%m-%dT%H:%M") if prazo and not encerrada else "",
        "situacao": "Inscrições encerradas" if encerrada else "Vagas esgotadas" if e.get("tem_vagas") is False else "",
        "link": link if link.startswith("https://") else "",
        "capa": _capa(e, capas),
    }


def interpretar(resposta, agora):
    capas, eventos = {}, []
    for e in resposta["eventos"]:
        if e.get("status") not in ("notStarted", "inProgress"):
            continue
        try:
            eventos.append(_publico(e, agora, capas))
        except (ValueError, TypeError, KeyError) as erro:
            print(f"Grex: evento ignorado, dado inesperado ({type(erro).__name__})", flush=True)
    eventos.sort(key=lambda e: (e["inicio"] or "9999", e["titulo"]))
    return eventos, capas


def ler_eventos():
    """Eventos públicos. Numa falha, vale a última leitura."""
    global _eventos, _capas, _proxima, situacao
    if not TOKEN:
        return []
    with _trava:
        if time.monotonic() >= _proxima:
            try:
                pedido = urllib.request.Request(ENDERECO, headers={"x-token": TOKEN, "User-Agent": "portal-videiramc"})
                with urllib.request.urlopen(pedido, timeout=15) as r:
                    _eventos, _capas = interpretar(json.load(r), datetime.now(FUSO))
                situacao = "ok"
                _proxima = time.monotonic() + VALIDADE
            except Exception as erro:
                motivo = f"HTTP {erro.code}" if isinstance(erro, urllib.error.HTTPError) else type(erro).__name__
                situacao = f"não deu para ler os eventos ({motivo})"
                print(f"Grex: {situacao}", flush=True)
                _proxima = time.monotonic() + ESPERA_ERRO
        return _eventos


def capa(nome):
    return _capas.get(nome)
