-- Consultas para analisar o histórico direto no MySQL.
USE cotacao_moedas;

-- 1. Última cotação de cada moeda e a variação em relação ao dia anterior
SELECT v.codigo, m.nome, v.data, v.valor, v.variacao_pct
FROM vw_variacao v
JOIN moeda m ON m.codigo = v.codigo
WHERE v.data = (SELECT MAX(data) FROM cotacao c WHERE c.codigo = v.codigo)
ORDER BY m.tipo, m.nome;

-- 2. Média, mínimo e máximo de cada mês
SELECT codigo,
       DATE_FORMAT(data, '%Y-%m') AS mes,
       COUNT(*)            AS dias_com_cotacao,
       ROUND(AVG(valor), 4) AS media,
       MIN(valor)          AS minimo,
       MAX(valor)          AS maximo
FROM cotacao
GROUP BY codigo, mes
ORDER BY codigo, mes;

-- 3. Variação de cada mês: último valor do mês comparado com o último do mês anterior.
-- Primeiro pego o fechamento do mês (o último dia com cotação), depois uso LAG.
WITH fechamento AS (
    SELECT codigo, DATE_FORMAT(data, '%Y-%m') AS mes, valor,
           ROW_NUMBER() OVER (PARTITION BY codigo, DATE_FORMAT(data, '%Y-%m') ORDER BY data DESC) AS posicao
    FROM cotacao
)
SELECT codigo, mes, valor AS fechamento,
       ROUND((valor / LAG(valor) OVER (PARTITION BY codigo ORDER BY mes) - 1) * 100, 2) AS variacao_mes_pct
FROM fechamento
WHERE posicao = 1
ORDER BY codigo, mes;

-- 4. As 5 maiores altas e as 5 maiores quedas de um dia, por moeda
WITH ranking AS (
    SELECT codigo, data, valor, variacao_pct,
           RANK() OVER (PARTITION BY codigo ORDER BY variacao_pct DESC) AS pos_alta,
           RANK() OVER (PARTITION BY codigo ORDER BY variacao_pct ASC)  AS pos_queda
    FROM vw_variacao
    WHERE variacao_pct IS NOT NULL
)
SELECT codigo, data, valor, variacao_pct,
       CASE WHEN pos_alta <= 5 THEN 'alta' ELSE 'queda' END AS tipo
FROM ranking
WHERE pos_alta <= 5 OR pos_queda <= 5
ORDER BY codigo, variacao_pct DESC;

-- 5. Volatilidade: desvio padrão da variação diária nos últimos 90 dias.
-- Quanto maior, mais a moeda oscila de um dia para o outro.
SELECT codigo,
       COUNT(*)                         AS dias,
       ROUND(STDDEV_SAMP(variacao_pct), 2) AS desvio_padrao_pct,
       ROUND(AVG(ABS(variacao_pct)), 2)    AS variacao_media_absoluta_pct
FROM vw_variacao
WHERE data >= (SELECT MAX(data) FROM cotacao) - INTERVAL 90 DAY
  AND variacao_pct IS NOT NULL
GROUP BY codigo
ORDER BY desvio_padrao_pct DESC;

-- 6. Quantos alertas cada moeda teve por mês
SELECT codigo, DATE_FORMAT(data, '%Y-%m') AS mes, COUNT(*) AS alertas
FROM vw_alerta
GROUP BY codigo, mes
ORDER BY mes, codigo;

-- 7. Quantos reais compravam 1 bitcoin em dólares: preço do BTC dividido pelo
-- dólar do mesmo dia. Só entram os dias úteis, porque no fim de semana não tem dólar.
SELECT b.data,
       b.valor              AS btc_em_reais,
       d.valor              AS dolar,
       ROUND(b.valor / d.valor, 2) AS btc_em_dolares
FROM cotacao b
JOIN cotacao d ON d.data = b.data AND d.codigo = 'USD'
WHERE b.codigo = 'BTC'
ORDER BY b.data DESC
LIMIT 10;

-- 8. Histórico das execuções do programa (para ver se o agendamento rodou)
SELECT id, inicio, TIMESTAMPDIFF(SECOND, inicio, fim) AS segundos, status,
       linhas_novas, linhas_atualizadas, mensagem
FROM execucao
ORDER BY id DESC
LIMIT 10;
