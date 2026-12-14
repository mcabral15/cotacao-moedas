# Contas do resumo. Ficam separadas do banco para dar para testar sem MySQL.

from datetime import timedelta


def valor_em(historico, dia):
    """Valor no dia pedido ou, se não teve cotação, no último dia antes dele.

    Isso resolve o fim de semana do dólar: a variação de 7 dias de uma
    segunda-feira compara com a segunda anterior, e se ela foi feriado,
    com a sexta antes dela.
    """
    candidato = None
    for linha in historico:
        if linha["data"] > dia:
            break
        candidato = linha
    return candidato["valor"] if candidato else None


def variacao(atual, anterior):
    """Variação em porcentagem, ou None quando não tem base para comparar."""
    if atual is None or not anterior:
        return None
    return round((atual / anterior - 1) * 100, 2)


def resumir(moeda, historico):
    """Monta a linha do resumo de uma moeda a partir do histórico ordenado."""
    if not historico:
        return None
    ultimo = historico[-1]
    dia = ultimo["data"]
    ultimos_30 = [linha["valor"] for linha in historico if linha["data"] > dia - timedelta(days=30)]
    var_dia = ultimo["variacao_pct"]
    limite = float(moeda["limite_alerta"])
    return {
        "codigo": moeda["codigo"],
        "nome": moeda["nome"],
        "data": dia,
        "valor": ultimo["valor"],
        "var_dia": var_dia,
        "var_7": variacao(ultimo["valor"], valor_em(historico, dia - timedelta(days=7))),
        "var_30": variacao(ultimo["valor"], valor_em(historico, dia - timedelta(days=30))),
        "max_30": max(ultimos_30),
        "min_30": min(ultimos_30),
        "alerta": var_dia is not None and abs(var_dia) >= limite,
    }
