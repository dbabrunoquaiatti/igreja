"""Eventos colocados à mão, que não estão no Grex. Aparecem junto com os outros na página de Eventos.

Cada evento tem uma ou mais datas (início e fim, no horário de São Paulo). Quando uma data passa, vale
a seguinte; depois da última, o evento vai sozinho para os encerrados. Depois de "inscricao_ate", o
link de inscrição fica indisponível.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("America/Sao_Paulo")

EVENTOS = [
    {
        "titulo": "HOLY FEST + CONFERÊNCIA PERTENCIMENTO 2027",
        "quando": "6 a 8 de fevereiro e 26 e 27 de março de 2027",
        "datas": [("2027-02-06T00:00", "2027-02-08T23:59"), ("2027-03-26T00:00", "2027-03-27T23:59")],
        "inscricao_ate": "2027-02-08T23:59",
        "local": "Igreja Videira Santo André",
        "valores": ["R$ 300,00 pelos dois eventos, ou 4x de R$ 75,00 no Pix"],
        "link": "https://videiraabc.com.br/eventos/holy-fest-conferencia-2027",
        # Capa pública, a mesma que a página de inscrição mostra
        "capa": "https://firebasestorage.googleapis.com/v0/b/videira-sa.firebasestorage.app/o/eventos%2Fbanner%2Fholy-fest-conferencia-2027.png?alt=media&token=5032c30c-31e6-4ed2-ad81-b94ffe30efa5",
        "descricao": """Fala, Radical Livre!
Chegou a hora de nos prepararmos para viver momentos históricos em 2027! 🔥
Vem aí a Holy Fest 2027 – WE BELONG e a nossa Conferência dos Vencedores – PERTENCIMENTO!
Garanta já o seu combo completo e prepare-se para viver dias de muita adoração, comunhão, crescimento e alinhamento com o propósito de Deus!
LIVRES, UHUAAAA! 🔥

🎪 1. HOLY FEST 2027
Prepare-se para uma experiência única de avivamento e comunhão intensa!
📅 Data: 06 a 08 de Fevereiro de 2027
📍 Locais: Igreja Videira Santo André e Videira Mauá Centro

🔥 2. CONFERÊNCIA PERTENCIMENTO 2027
Uma família, uma só fé e milhares de pessoas reunidas para celebrar Jesus e viver tudo o que Deus tem preparado para nós!
📅 Data: 26 e 27 de Março de 2027
📍 Local: Expo Center Norte, São Paulo

💳 Investimento e Formas de Pagamento
Para facilitar a sua participação nos dois eventos, preparamos condições especiais com pagamento via PIX ou Cartão de Crédito Parcelado:

🎟️ Opção 1 – Pagamento Total (PIX ou Cartão):
Faça a aquisição do ticket "Ingresso Total" no valor de R$ 300,00 e a sua entrada já estará garantida nos 2 eventos.
💰 Valor Total (Combo): R$ 300,00

🎟️ Opção 2 – Pagamento Parcelado (PIX):
Faça a aquisição de 4 tickets "Ingresso Parcelado" no valor de R$ 75,00 (uma vez por mês). Mantendo o pagamento em dia, a sua entrada estará garantida nos 2 eventos!

Você faz parte dessa história e não pode ficar de fora. Faça já a sua inscrição e garanta a sua vaga! 🙌✨""",
    },
]


def _publico(e, agora):
    inicio, fim = next((d for d in e["datas"] if d[1] >= agora), e["datas"][-1])
    aberta = agora <= e["inscricao_ate"]
    return {
        "titulo": e["titulo"], "tipo": "", "encerrado": False, "quando": e["quando"], "inicio": inicio, "fim": fim,
        "local": e["local"], "descricao": e["descricao"], "valores": e["valores"], "link": e["link"], "capa": e["capa"],
        "prazo": e["inscricao_ate"] if aberta else "", "situacao": "" if aberta else "Inscrições encerradas",
    }


def juntar(eventos, agora=None):
    """Os eventos do Grex mais os manuais, do mais antigo para o mais novo."""
    agora = agora or datetime.now(FUSO).strftime("%Y-%m-%dT%H:%M")
    return sorted([*eventos, *(_publico(e, agora) for e in EVENTOS)], key=lambda e: (e["inicio"] or "9999", e["titulo"]))
