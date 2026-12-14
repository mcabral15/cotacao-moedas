# Busca as cotações nas duas APIs públicas usadas no projeto.
# Usei só a biblioteca padrão do Python (urllib e json), sem instalar nada.

import json
import logging
import time
from datetime import date, datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

log = logging.getLogger(__name__)

# Códigos das séries no SGS, o sistema de séries do Banco Central.
# 1 = dólar (venda), 21619 = euro (venda)
SERIES_BCB = {"USD": 1, "EUR": 21619}

# Nome de cada cripto na API da CoinGecko
CRIPTOS = {"BTC": "bitcoin", "ETH": "ethereum"}

# A CoinGecko gratuita só devolve até 365 dias de histórico
MAX_DIAS_CRIPTO = 365

TENTATIVAS = 3


class ErroFonte(Exception):
    """A API não respondeu nem depois de tentar de novo."""


def baixar_json(url):
    """Faz a requisição e devolve a resposta já convertida de JSON.

    Se a conexão cair ou a API pedir para esperar (erro 429), tenta de novo
    até 3 vezes, esperando um pouco mais a cada vez.
    """
    pedido = Request(url, headers={"User-Agent": "cotacao-moedas/1.0"})
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            with urlopen(pedido, timeout=30) as resposta:
                return json.loads(resposta.read().decode("utf-8"))
        except HTTPError as erro:
            # 404 no Banco Central quer dizer que não há cotação no período
            # (por exemplo, pedi só um sábado). Não é erro de verdade.
            if erro.code == 404:
                return []
            if erro.code != 429 and erro.code < 500:
                raise ErroFonte(f"{url} respondeu {erro.code}") from erro
            motivo = f"HTTP {erro.code}"
        except (URLError, TimeoutError) as erro:
            motivo = str(erro)
        if tentativa < TENTATIVAS:
            espera = 5 * tentativa
            log.warning("tentativa %d falhou (%s), tentando de novo em %ds", tentativa, motivo, espera)
            time.sleep(espera)
    raise ErroFonte(f"não consegui acessar {url} depois de {TENTATIVAS} tentativas")


def buscar_moeda(codigo, inicio, fim):
    """Cotações diárias de dólar ou euro entre duas datas.

    O Banco Central só publica em dia útil, então fim de semana e feriado
    não aparecem na lista.
    """
    serie = SERIES_BCB[codigo]
    url = (
        f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados"
        f"?formato=json&dataInicial={inicio:%d/%m/%Y}&dataFinal={fim:%d/%m/%Y}"
    )
    cotacoes = []
    for linha in baixar_json(url):
        # a API manda a data como "11/12/2026" e o valor como texto "5.7407"
        dia = datetime.strptime(linha["data"], "%d/%m/%Y").date()
        cotacoes.append((dia, float(linha["valor"])))
    return cotacoes


def buscar_cripto(codigo, inicio, hoje=None):
    """Preço diário em reais de uma cripto, de uma data até hoje.

    A CoinGecko pede quantos dias voltar, não a data inicial, então faço a
    conta e depois descarto o que vier antes do início. Ela devolve o horário
    em milissegundos e, no dia de hoje, manda mais de um preço (o de 0h e o
    de agora). Fico só com o último de cada dia.
    """
    hoje = hoje or date.today()
    dias = min(max((hoje - inicio).days + 1, 1), MAX_DIAS_CRIPTO)
    url = (
        f"https://api.coingecko.com/api/v3/coins/{CRIPTOS[codigo]}/market_chart"
        f"?vs_currency=brl&days={dias}&interval=daily"
    )
    por_dia = {}
    for milissegundos, preco in baixar_json(url)["prices"]:
        dia = datetime.fromtimestamp(milissegundos / 1000).date()
        if dia >= inicio:
            por_dia[dia] = preco  # se o dia repetir, o mais recente sobrescreve
    return sorted(por_dia.items())


def buscar(codigo, inicio, hoje=None):
    """Escolhe a fonte certa pelo código da moeda."""
    hoje = hoje or date.today()
    if codigo in SERIES_BCB:
        return buscar_moeda(codigo, inicio, hoje)
    if codigo in CRIPTOS:
        return buscar_cripto(codigo, inicio, hoje)
    raise ValueError(f"moeda desconhecida: {codigo}")
