"""Lê a agenda pública do Google (feed iCal) e devolve os eventos prontos para a página."""
import html
import os
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events

AGENDA_ID = os.environ.get("AGENDA_ID", "gpb78uq4ffd9cq9c816pdne7mo@group.calendar.google.com")
FEED = f"https://calendar.google.com/calendar/ical/{urllib.parse.quote(AGENDA_ID, safe='')}/public/basic.ics"
FUSO = ZoneInfo("America/Sao_Paulo")
VALIDADE = 300      # segundos entre consultas ao Google, somando todos os visitantes
ESPERA_ERRO = 30    # segundos até tentar de novo depois de uma falha
MESES_A_FRENTE = 12


def _simples(texto):
    """Sem acento e em minúsculas, para comparar palavras."""
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)).casefold()


# Eventos com uma destas palavras no título não aparecem no portal. AGENDA_OCULTAR soma outras, separadas por vírgula.
OCULTAR = [_simples(p.strip()) for p in ["Presbitério", *os.environ.get("AGENDA_OCULTAR", "").split(",")] if p.strip()]

_trava = threading.Lock()
_eventos, _proxima = None, 0.0


def _texto(valor):
    """Texto puro: a descrição do Google pode vir em HTML."""
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d)>", "\n", str(valor or ""))
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    # O convite do Google Meet é para quem participa da reunião, não para visitantes
    t = re.sub(r"(?s)Join with Google Meet:.*?(Learn more about Meet at:\s*\S+|\Z)", "", t)
    t = re.sub(r"https://meet\.google\.com/\S+", "", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def _local(d):
    d = d.astimezone(FUSO) if d.tzinfo else d
    return d.strftime("%Y-%m-%dT%H:%M")


def _evento(e):
    inicio = e.decoded("DTSTART")
    fim = e.decoded("DTEND", None)
    if fim is None:
        fim = inicio + e.decoded("DURATION", timedelta(0))
    dia_inteiro = not isinstance(inicio, datetime)
    if dia_inteiro:
        # No iCal o fim é o dia seguinte ao último
        fim = max(inicio, fim - timedelta(days=1))
    return {
        "titulo": _texto(e.get("SUMMARY")) or "Evento",
        "inicio": inicio.isoformat() if dia_inteiro else _local(inicio),
        "fim": fim.isoformat() if dia_inteiro else _local(fim),
        "diaInteiro": dia_inteiro,
        "local": _texto(e.get("LOCATION")),
        "descricao": _texto(e.get("DESCRIPTION")),
    }


def interpretar(ics, hoje):
    """Eventos do início deste mês até MESES_A_FRENTE, com as repetições já abertas."""
    de = hoje.replace(day=1)
    ate = de + timedelta(days=31 * MESES_A_FRENTE)
    achados = recurring_ical_events.of(icalendar.Calendar.from_ical(ics), skip_bad_series=True).between(de, ate)
    eventos = [_evento(e) for e in achados if str(e.get("STATUS", "")).upper() != "CANCELLED"]
    eventos = [e for e in eventos if not any(p in _simples(e["titulo"]) for p in OCULTAR)]
    return sorted(eventos, key=lambda e: (e["inicio"], e["titulo"]))


def ler_agenda():
    """Lista de eventos, ou None se o Google nunca respondeu. Numa falha, vale a última leitura."""
    global _eventos, _proxima
    with _trava:
        if time.monotonic() >= _proxima:
            try:
                with urllib.request.urlopen(FEED, timeout=10) as r:
                    _eventos = interpretar(r.read(), datetime.now(FUSO).date())
                _proxima = time.monotonic() + VALIDADE
            except Exception as erro:
                print(f"Agenda: não deu para ler o Google ({erro})", flush=True)
                _proxima = time.monotonic() + ESPERA_ERRO
        return _eventos
