# Tudo o que conversa com o MySQL fica aqui.

import os

import mysql.connector


def conectar():
    """Abre a conexão usando variáveis de ambiente, com padrão para rodar local.

    Assim a senha não fica escrita no código.
    """
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORTA", "3306")),
        user=os.getenv("MYSQL_USUARIO", "root"),
        password=os.getenv("MYSQL_SENHA", ""),
        database=os.getenv("MYSQL_BANCO", "cotacao_moedas"),
    )


def listar_moedas(con):
    cur = con.cursor(dictionary=True)
    cur.execute("SELECT codigo, nome, tipo, limite_alerta FROM moeda ORDER BY tipo, nome")
    return cur.fetchall()


def ultima_data(con, codigo):
    """Data da cotação mais recente já guardada, ou None se ainda não tem nada."""
    cur = con.cursor()
    cur.execute("SELECT MAX(data) FROM cotacao WHERE codigo = %s", (codigo,))
    return cur.fetchone()[0]


def salvar_cotacoes(con, codigo, cotacoes):
    """Grava as cotações e devolve (novas, atualizadas).

    Uso INSERT ... ON DUPLICATE KEY UPDATE porque o preço de cripto do dia
    de hoje muda: na próxima execução ele é atualizado em vez de dar erro
    de chave duplicada. O MySQL devolve rowcount 1 quando inseriu, 2 quando
    atualizou e 0 quando o valor era igual.
    """
    cur = con.cursor()
    novas = atualizadas = 0
    for dia, valor in cotacoes:
        cur.execute(
            "INSERT INTO cotacao (codigo, data, valor) VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE valor = VALUES(valor)",
            (codigo, dia, round(valor, 4)),
        )
        if cur.rowcount == 1:
            novas += 1
        elif cur.rowcount == 2:
            atualizadas += 1
    con.commit()
    return novas, atualizadas


def registrar_execucao(con, inicio, fim, status, novas, atualizadas, mensagem=None):
    cur = con.cursor()
    cur.execute(
        "INSERT INTO execucao (inicio, fim, status, linhas_novas, linhas_atualizadas, mensagem) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (inicio, fim, status, novas, atualizadas, (mensagem or "")[:500] or None),
    )
    con.commit()


def historico(con, codigo):
    """Histórico completo de uma moeda já com variação e média da view."""
    cur = con.cursor(dictionary=True)
    cur.execute(
        "SELECT data, valor, variacao_pct, media_7 FROM vw_variacao "
        "WHERE codigo = %s ORDER BY data",
        (codigo,),
    )
    return [
        {
            "data": linha["data"],
            "valor": float(linha["valor"]),
            "variacao_pct": None if linha["variacao_pct"] is None else float(linha["variacao_pct"]),
            "media_7": float(linha["media_7"]),
        }
        for linha in cur.fetchall()
    ]


def alertas(con, desde):
    cur = con.cursor(dictionary=True)
    cur.execute(
        "SELECT codigo, nome, data, valor, variacao_pct, limite_alerta FROM vw_alerta "
        "WHERE data >= %s ORDER BY data DESC, codigo",
        (desde,),
    )
    return cur.fetchall()


def ultimas_execucoes(con, quantidade=10):
    cur = con.cursor(dictionary=True)
    cur.execute("SELECT * FROM execucao ORDER BY id DESC LIMIT %s", (quantidade,))
    return cur.fetchall()
