"""Selic, IPCA 12m e dólar do dia, direto do BCB (mesma fonte e formato da
linha "Hoje" do Panorama, em Analise-de-pendencias-Compras/indicadores_mercado.py).

Nada aqui chama st.* - o app.py cuida do cache. O que o BCB não devolver
simplesmente fica de fora da faixa.
"""
import datetime
import html

import requests

TIMEOUT = 8
JANELA_DIAS = 120  # cobre a série mensal (IPCA) e o fim de semana do dólar

URL_SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial={inicio}&dataFinal={fim}"

# chave -> (código da série no SGS, rótulo, fonte)
SERIES = {
    "selic": (432, "Selic", "BCB/SGS 432 – meta Selic"),
    "ipca_12m": (13522, "IPCA 12m", "BCB/SGS 13522 – IPCA acumulado 12 meses"),
    "dolar": (1, "Dólar", "BCB/SGS 1 – dólar PTAX venda"),
}


def buscar_sgs(codigo, get=requests.get, hoje=None):
    """Último valor da série até hoje: {'valor': float, 'data': 'dd/mm/aaaa'}.
    A meta Selic (432) já traz datas futuras, por isso a busca é por janela
    de datas terminando hoje (e não "ultimos/1")."""
    hoje = hoje or datetime.date.today()
    inicio = hoje - datetime.timedelta(days=JANELA_DIAS)
    url = URL_SGS.format(codigo=codigo, inicio=inicio.strftime("%d/%m/%Y"), fim=hoje.strftime("%d/%m/%Y"))
    resp = get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    validos = [l for l in resp.json() if datetime.datetime.strptime(l["data"], "%d/%m/%Y").date() <= hoje]
    if not validos:
        raise ValueError(f"série {codigo} sem observação até {hoje}")
    ultimo = max(validos, key=lambda l: datetime.datetime.strptime(l["data"], "%d/%m/%Y"))
    return {"valor": float(str(ultimo["valor"]).replace(",", ".")), "data": ultimo["data"]}


def buscar_indicadores(get=requests.get):
    resultado = {}
    for chave, (codigo, _, _) in SERIES.items():
        try:
            resultado[chave] = buscar_sgs(codigo, get)
        except Exception:  # rede, HTTP, JSON inesperado: segue sem esse valor
            pass
    return resultado


def _br(valor, casas=2):
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_valor(chave, valor):
    if chave == "dolar":
        return f"R$ {_br(valor)}"
    if chave == "selic":
        return f"{_br(valor)}% a.a."
    return f"{_br(valor)}%"


def html_hoje(indicadores):
    """Faixa "Hoje (dd/mm) Selic · IPCA 12m · Dólar"; vazia se nada veio."""
    itens = []
    for chave, (_, rotulo, fonte) in SERIES.items():
        item = indicadores.get(chave)
        if not item:
            continue
        itens.append(
            f'<span class="ind-item" title="{html.escape(fonte)} · {item["data"]}">'
            f'<span class="ind-rot">{html.escape(rotulo)}</span> '
            f'<b>{html.escape(formatar_valor(chave, item["valor"]))}</b></span>'
        )
    if not itens:
        return ""
    dolar = indicadores.get("dolar")
    titulo = f"Hoje ({dolar['data'][:5]})" if dolar else "Hoje"
    sep = '<span class="ind-sep">·</span>'
    return f'<div class="ind-mercado"><span class="ind-tit">{titulo}</span>{sep.join(itens)}</div>'
