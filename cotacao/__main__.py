# Ponto de entrada: python -m cotacao [atualizar | relatorio | tudo]

import argparse
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from cotacao import banco, fontes, relatorio

PASTA_SAIDA = Path(__file__).resolve().parent.parent / "saida"
log = logging.getLogger("cotacao")


def configurar_log():
    PASTA_SAIDA.mkdir(exist_ok=True)
    formato = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    raiz = logging.getLogger()
    raiz.setLevel(logging.INFO)
    # o conector do MySQL escreve detalhes internos no log, que não interessam
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)
    # um arquivo de log para consultar depois, já que o agendamento roda sem
    # janela aberta, e a tela para quando eu rodo na mão
    for handler in (logging.FileHandler(PASTA_SAIDA / "execucao.log", encoding="utf-8"),
                    logging.StreamHandler(sys.stdout)):
        handler.setFormatter(formato)
        raiz.addHandler(handler)


def atualizar(con, dias_iniciais):
    """Busca nas APIs só o que ainda não está no banco.

    Começo pela última data guardada (e não pelo dia seguinte) para
    regravar o preço de cripto de hoje, que ainda estava mudando quando
    foi salvo. Se a moeda ainda não tem nada, carrega o último ano.
    """
    hoje = date.today()
    total_novas = total_atualizadas = 0
    falhas = []
    for moeda in banco.listar_moedas(con):
        codigo = moeda["codigo"]
        inicio = banco.ultima_data(con, codigo) or hoje - timedelta(days=dias_iniciais)
        try:
            cotacoes = fontes.buscar(codigo, inicio, hoje)
        except fontes.ErroFonte as erro:
            # uma fonte fora do ar não impede as outras de atualizar
            log.error("%s: %s", codigo, erro)
            falhas.append(codigo)
            continue
        novas, atualizadas = banco.salvar_cotacoes(con, codigo, cotacoes)
        total_novas += novas
        total_atualizadas += atualizadas
        log.info("%s: %d novas, %d atualizadas (desde %s)", codigo, novas, atualizadas, f"{inicio:%d/%m/%Y}")
    return total_novas, total_atualizadas, falhas


def gerar_relatorio(con):
    moedas = banco.listar_moedas(con)
    historicos = {m["codigo"]: banco.historico(con, m["codigo"]) for m in moedas}
    agora = datetime.now()
    caminho = PASTA_SAIDA / f"cotacoes_{agora:%Y-%m-%d}.xlsx"
    relatorio.gerar(
        caminho,
        moedas,
        historicos,
        banco.alertas(con, relatorio.inicio_alertas()),
        banco.ultimas_execucoes(con),
        agora,
    )
    log.info("relatório salvo em %s", caminho)
    return caminho


def main(argumentos=None):
    parser = argparse.ArgumentParser(prog="cotacao", description="Cotações de moedas e cripto em reais")
    parser.add_argument("acao", nargs="?", default="tudo", choices=["atualizar", "relatorio", "tudo"])
    parser.add_argument("--dias-iniciais", type=int, default=365,
                        help="quantos dias buscar quando a moeda ainda não tem histórico (padrão 365)")
    args = parser.parse_args(argumentos)

    configurar_log()
    inicio = datetime.now()
    try:
        con = banco.conectar()
    except Exception as erro:
        log.error("não consegui conectar no MySQL: %s", erro)
        return 1

    codigo_saida = 0
    try:
        if args.acao in ("atualizar", "tudo"):
            novas, atualizadas, falhas = atualizar(con, args.dias_iniciais)
            status = "erro" if falhas else "ok"
            mensagem = f"falhou: {', '.join(falhas)}" if falhas else None
            banco.registrar_execucao(con, inicio, datetime.now(), status, novas, atualizadas, mensagem)
            if falhas:
                codigo_saida = 2
        if args.acao in ("relatorio", "tudo"):
            gerar_relatorio(con)
    except Exception as erro:
        log.exception("erro inesperado")
        banco.registrar_execucao(con, inicio, datetime.now(), "erro", 0, 0, str(erro))
        codigo_saida = 1
    finally:
        con.close()
    return codigo_saida


if __name__ == "__main__":
    sys.exit(main())
