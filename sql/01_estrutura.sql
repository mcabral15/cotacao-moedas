-- Estrutura do banco de cotações.
-- Guarda uma cotação por moeda por dia. O programa em Python só insere e
-- atualiza, os cálculos de variação ficam nas views lá embaixo.

DROP DATABASE IF EXISTS cotacao_moedas;
CREATE DATABASE cotacao_moedas CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE cotacao_moedas;

-- Cada moeda acompanhada. O limite de alerta é a variação de um dia (em %)
-- que já vale a pena destacar. Cripto oscila muito mais, por isso o limite
-- dela é maior.
CREATE TABLE moeda (
    codigo          VARCHAR(5)   PRIMARY KEY,
    nome            VARCHAR(40)  NOT NULL,
    tipo            ENUM('fiduciaria', 'cripto') NOT NULL,
    fonte           VARCHAR(60)  NOT NULL,
    limite_alerta   DECIMAL(4,2) NOT NULL
);

INSERT INTO moeda VALUES
    ('USD', 'Dólar americano', 'fiduciaria', 'Banco Central - SGS série 1',     1.00),
    ('EUR', 'Euro',            'fiduciaria', 'Banco Central - SGS série 21619', 1.00),
    ('BTC', 'Bitcoin',         'cripto',     'CoinGecko',                       4.00),
    ('ETH', 'Ethereum',        'cripto',     'CoinGecko',                       5.00);

-- Valor em reais. A chave (codigo, data) impede guardar o mesmo dia duas vezes.
CREATE TABLE cotacao (
    codigo         VARCHAR(5)    NOT NULL,
    data           DATE          NOT NULL,
    valor          DECIMAL(14,4) NOT NULL,
    atualizado_em  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP
                                 ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (codigo, data),
    CONSTRAINT fk_cotacao_moeda FOREIGN KEY (codigo) REFERENCES moeda (codigo),
    CONSTRAINT ck_cotacao_valor CHECK (valor > 0)
);

-- Uma linha por vez que o programa rodou, para saber se o agendamento
-- está funcionando e quando deu erro.
CREATE TABLE execucao (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    inicio         DATETIME     NOT NULL,
    fim            DATETIME     NOT NULL,
    status         ENUM('ok', 'erro') NOT NULL,
    linhas_novas   INT          NOT NULL DEFAULT 0,
    linhas_atualizadas INT      NOT NULL DEFAULT 0,
    mensagem       VARCHAR(500)
);

-- Variação de um dia para o outro e média móvel de 7 cotações.
-- Para dólar e euro são 7 dias úteis, porque o Banco Central não publica
-- no fim de semana. Para cripto são 7 dias corridos.
CREATE VIEW vw_variacao AS
SELECT
    c.codigo,
    c.data,
    c.valor,
    LAG(c.valor) OVER w AS valor_anterior,
    ROUND((c.valor / LAG(c.valor) OVER w - 1) * 100, 2) AS variacao_pct,
    ROUND(AVG(c.valor) OVER (PARTITION BY c.codigo ORDER BY c.data
                             ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 4) AS media_7
FROM cotacao c
WINDOW w AS (PARTITION BY c.codigo ORDER BY c.data);

-- Dias em que a variação passou do limite da moeda.
CREATE VIEW vw_alerta AS
SELECT v.codigo, m.nome, v.data, v.valor, v.variacao_pct, m.limite_alerta
FROM vw_variacao v
JOIN moeda m ON m.codigo = v.codigo
WHERE ABS(v.variacao_pct) >= m.limite_alerta;
