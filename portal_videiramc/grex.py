"""Lê os eventos e os pastores do Grex pelo integrador e entrega às páginas só o que é público.

Precisa da variável GREX_TOKEN. A resposta do integrador traz arrecadação, inscritos, nomes de
responsáveis e datas de nascimento: nada disso sai daqui, porque cada evento e cada pastor é
montado campo a campo.
"""
import base64
import hashlib
import io
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image

ENDERECO = "https://videiramc.qbdigital.com.br/webhook/grex-"  # + eventos ou pessoas
TOKEN = os.environ.get("GREX_TOKEN", "").strip()
FUSO = ZoneInfo("America/Sao_Paulo")
VALIDADE = 600      # segundos entre consultas, somando todos os visitantes (o Grex muda a cada 6 horas)
ESPERA_ERRO = 60
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro")
CAPA_MAX = 1000     # reduz as capas para não pesar no Wi-Fi

_trava = threading.Lock()
_eventos, _capas, _proxima = [], {}, 0.0
_trava_pastores = threading.Lock()
_pastores, _retratos, _proxima_pastores = [], {}, 0.0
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


def _imagem(rota, id_grex, b64, antigas, novas):
    """Guarda a imagem reduzida e devolve o endereço dela."""
    if not b64:
        return ""
    nome = f"{int(id_grex)}-{hashlib.sha256(b64.encode()).hexdigest()[:10]}"
    if nome not in antigas:
        try:
            foto = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
            foto.thumbnail((CAPA_MAX, CAPA_MAX))
            saida = io.BytesIO()
            foto.save(saida, "JPEG", quality=80, progressive=True)
        except (OSError, ValueError):
            return ""
        novas[nome] = saida.getvalue()
    else:
        novas[nome] = antigas[nome]
    return f"api/{rota}/{nome}.jpg"


def _publico(e, agora, capas):
    inicio, fim, prazo = _data(e.get("inicio")), _data(e.get("fim")), _data(e.get("prazo_inscricao"))
    cidade = "/".join(p for p in (_texto(e.get("cidade")), _texto(e.get("uf"))) if p)
    endereco, link = _texto(e.get("endereco")), _texto(e.get("link_inscricao"))
    encerrada = bool(prazo and prazo < agora)
    return {
        "titulo": _texto(e.get("nome")) or "Evento",
        "tipo": _texto(e.get("tipo_descricao")),
        "encerrado": e.get("status") == "finished",
        "inicio": inicio.strftime("%Y-%m-%dT%H:%M") if inicio else "",
        "fim": fim.strftime("%Y-%m-%dT%H:%M") if fim else "",
        "local": endereco if cidade.split("/")[0].lower() in endereco.lower() else ", ".join(p for p in (endereco, cidade) if p),
        "descricao": _texto(e.get("descricao")),
        "valores": _valores(e.get("valores"), agora),
        "prazo": prazo.strftime("%Y-%m-%dT%H:%M") if prazo and not encerrada else "",
        "situacao": "Inscrições encerradas" if encerrada else "Vagas esgotadas" if e.get("tem_vagas") is False else "",
        "link": link if link.startswith("https://") else "",
        # Horizontal, senão vertical, senão nenhuma
        "capa": _imagem("eventos", e["id_grex"], e.get("capa_base64") or e.get("capa_mobile_base64"), _capas, capas),
    }


def interpretar(resposta, agora):
    capas, eventos = {}, []
    for e in resposta["eventos"]:
        if e.get("status") not in ("notStarted", "inProgress", "finished"):
            continue
        try:
            eventos.append(_publico(e, agora, capas))
        except (ValueError, TypeError, KeyError) as erro:
            print(f"Grex: evento ignorado, dado inesperado ({type(erro).__name__})", flush=True)
    eventos.sort(key=lambda e: (e["inicio"] or "9999", e["titulo"]))
    return eventos, capas


def _aniversario(valor):
    """"05/03" vira "5 de março". O ano de nascimento não é usado."""
    partes = re.fullmatch(r"(\d{1,2})/(\d{1,2})", _texto(valor))
    if not partes or not 1 <= int(partes[2]) <= 12:
        return ""
    return f"{int(partes[1])} de {MESES[int(partes[2]) - 1]}"


def interpretar_pastores(resposta):
    """Só nome, função, foto e dia do aniversário de quem é Pastor ou Obreiro, em ordem alfabética."""
    retratos, pastores = {}, []
    for p in resposta["pessoas"]:
        if _texto(p.get("funcao")).lower() not in ("pastor", "pastora", "obreiro", "obreira") or not _texto(p.get("nome")):
            continue
        nomes = _texto(p["nome"]).split()
        pastores.append({
            "nome": " ".join(dict.fromkeys((nomes[0], nomes[-1]))),  # só o primeiro e o último
            "funcao": _texto(p["funcao"]).capitalize(),  # vira o selo do card
            "aniversario": _aniversario(p.get("aniversario")),
            "foto": _imagem("pastores", p["id_grex"], p.get("foto_base64"), _retratos, retratos),
        })
    pastores.sort(key=lambda p: p["nome"].casefold())
    return pastores, retratos


def _consultar(assunto):
    pedido = urllib.request.Request(ENDERECO + assunto, headers={"x-token": TOKEN, "User-Agent": "portal-videiramc"})
    with urllib.request.urlopen(pedido, timeout=15) as r:
        return json.load(r)


def _motivo(erro):
    return f"HTTP {erro.code}" if isinstance(erro, urllib.error.HTTPError) else type(erro).__name__


def ler_eventos():
    """Eventos públicos. Numa falha, vale a última leitura."""
    global _eventos, _capas, _proxima, situacao
    if not TOKEN:
        return []
    with _trava:
        if time.monotonic() >= _proxima:
            try:
                _eventos, _capas = interpretar(_consultar("eventos"), datetime.now(FUSO))
                situacao = "ok"
                _proxima = time.monotonic() + VALIDADE
            except Exception as erro:
                situacao = f"não deu para ler os eventos ({_motivo(erro)})"
                print(f"Grex: {situacao}", flush=True)
                _proxima = time.monotonic() + ESPERA_ERRO
        return _eventos


def ler_pastores():
    """Pastores e obreiros para a página. Numa falha, vale a última leitura."""
    global _pastores, _retratos, _proxima_pastores
    if not TOKEN:
        return []
    with _trava_pastores:
        if time.monotonic() >= _proxima_pastores:
            try:
                _pastores, _retratos = interpretar_pastores(_consultar("pessoas"))
                _proxima_pastores = time.monotonic() + VALIDADE
            except Exception as erro:
                print(f"Grex: não deu para ler os pastores ({_motivo(erro)})", flush=True)
                _proxima_pastores = time.monotonic() + ESPERA_ERRO
        return _pastores


def capa(nome):
    return _capas.get(nome)


def retrato(nome):
    return _retratos.get(nome)
