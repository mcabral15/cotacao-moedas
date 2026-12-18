# Cotação de moedas

Programa em Python que busca todo dia a cotação do dólar, do euro, do bitcoin e do ethereum em reais, guarda o histórico no MySQL e gera um relatório em Excel com variação, gráficos e alertas quando alguma moeda sobe ou cai mais que o normal.

![Histórico e gráfico do bitcoin no relatório](prints/relatorio-bitcoin.png)

**Resultado principal:** com um comando, ou sozinho no horário agendado, o programa atualiza um ano de histórico das 4 moedas e entrega a planilha pronta, com os dias de variação fora do normal separados em uma aba.

## Objetivo

Os meus outros projetos são todos de estoque, e eu queria praticar outra coisa: automatizar uma tarefa que se repete todo dia, pegando dados de uma API de verdade em vez de dados que eu mesmo inventei. A ideia foi montar o caminho completo que aparece em vaga de dados: buscar o dado, guardar, calcular e entregar um relatório pronto, sem ninguém precisar abrir site nenhum.

As cotações são reais e vêm de duas APIs públicas e gratuitas, que não pedem cadastro:

- **Banco Central (SGS):** dólar (série 1) e euro (série 21619), valor de venda. Só tem dia útil.
- **CoinGecko:** bitcoin e ethereum em reais. Tem todos os dias, inclusive fim de semana.

## Tecnologias

- Python 3.12 (urllib, json, logging, argparse, unittest)
- MySQL 8.4, com mysql-connector-python
- openpyxl para gerar o Excel
- Agendador de Tarefas do Windows (PowerShell)
- Git

## Estrutura

```
cotacao/__main__.py    ponto de entrada: atualizar, relatorio ou tudo
cotacao/fontes.py      busca nas APIs, com novas tentativas se a internet falhar
cotacao/banco.py       leitura e gravação no MySQL
cotacao/calculos.py    contas do resumo (variação de 7 e 30 dias, máximo, mínimo, alerta)
cotacao/relatorio.py   monta a planilha
sql/01_estrutura.sql   tabelas e views
sql/02_consultas.sql   consultas de análise
scripts/agendar.ps1    cria a tarefa diária no Windows
tests/                 testes automáticos
docs/                  relatório de exemplo e resultado das consultas
prints/                imagens do relatório
```

## Modelo do banco

```mermaid
erDiagram
    moeda ||--o{ cotacao : "tem"
    moeda {
        varchar codigo PK
        varchar nome
        enum tipo "fiduciaria ou cripto"
        varchar fonte
        decimal limite_alerta
    }
    cotacao {
        varchar codigo PK, FK
        date data PK
        decimal valor
        datetime atualizado_em
    }
    execucao {
        int id PK
        datetime inicio
        datetime fim
        enum status
        int linhas_novas
        int linhas_atualizadas
        varchar mensagem
    }
```

A chave da `cotacao` é `(codigo, data)`, então não tem como a mesma moeda ter dois valores no mesmo dia. A tabela `execucao` guarda cada vez que o programa rodou, para eu saber se o agendamento funcionou.

As contas ficam em duas views:

- `vw_variacao`: usa `LAG` para comparar com o dia anterior e `AVG ... ROWS BETWEEN 6 PRECEDING` para a média móvel de 7 cotações.
- `vw_alerta`: mostra os dias em que a variação passou do limite da moeda. Coloquei 1% para dólar e euro, 4% para bitcoin e 5% para ethereum, porque cripto oscila bem mais e com 1% quase todo dia seria alerta.

## Como funciona a atualização

Na primeira vez, o programa busca o último ano inteiro. Depois disso ele olha a última data que já está no banco e busca só dali para frente. Ele começa pela última data e não pelo dia seguinte por causa da cripto: o preço de hoje ainda está mudando quando é salvo, então na próxima execução ele é regravado. Para isso usei `INSERT ... ON DUPLICATE KEY UPDATE`, que insere se o dia não existe e atualiza se já existe.

Se uma das APIs estiver fora do ar, o programa tenta de novo até 3 vezes, esperando 5 e depois 10 segundos. Se mesmo assim não conseguir, ele segue com as outras moedas e registra o erro na tabela `execucao` e no arquivo `saida/execucao.log`. Uma API fora do ar não impede as outras de atualizar.

## Como executar

1. Instale as bibliotecas:

   ```
   pip install -r requirements.txt
   ```

2. Crie o banco:

   ```
   mysql -u root -p < sql/01_estrutura.sql
   ```

3. Se o seu MySQL tiver senha ou outro usuário, defina as variáveis de ambiente `MYSQL_USUARIO`, `MYSQL_SENHA`, `MYSQL_HOST` e `MYSQL_PORTA`. Sem elas o programa usa `root` sem senha em `127.0.0.1:3306`.

4. Rode:

   ```
   python -m cotacao tudo          atualiza e gera o relatório
   python -m cotacao atualizar     só atualiza o banco
   python -m cotacao relatorio     só gera o relatório com o que já tem
   ```

   O relatório sai em `saida/cotacoes_AAAA-MM-DD.xlsx`.

5. Para rodar sozinho todo dia, no PowerShell, dentro da pasta do projeto:

   ```
   .\scripts\agendar.ps1                  todo dia às 19h
   .\scripts\agendar.ps1 -Horario 08:30   outro horário
   .\scripts\agendar.ps1 -Remover         apaga a tarefa
   ```

   A tarefa é criada só para o seu usuário e não precisa de administrador. O MySQL precisa estar ligado no horário.

6. Testes:

   ```
   python -m unittest -v
   ```

   São 16 testes. Os de `test_fontes.py` não acessam a internet: troco a função que faz a requisição por uma resposta pronta, no mesmo formato da API, e assim consigo testar até o caso de a internet cair.

## Exemplos de resultado

Primeira execução, carregando um ano:

```
BTC: 366 novas, 0 atualizadas (desde 14/12/2025)
ETH: 366 novas, 0 atualizadas (desde 14/12/2025)
EUR: 248 novas, 0 atualizadas (desde 14/12/2025)
USD: 248 novas, 0 atualizadas (desde 14/12/2025)
relatório salvo em saida\cotacoes_2026-12-14.xlsx
```

Rodando de novo logo depois, não tem nada novo para buscar:

```
USD: 0 novas, 0 atualizadas (desde 11/12/2026)
EUR: 0 novas, 0 atualizadas (desde 11/12/2026)
BTC: 0 novas, 0 atualizadas (desde 14/12/2026)
ETH: 0 novas, 0 atualizadas (desde 14/12/2026)
```

O relatório tem uma aba de resumo, uma aba por moeda com o histórico e o gráfico dos últimos 90 dias, uma aba de alertas e uma com as últimas execuções.

![Resumo](prints/relatorio-resumo.png)

![Dólar](prints/relatorio-dolar.png)

![Alertas](prints/relatorio-alertas.png)

A planilha completa está em `docs/exemplo-relatorio.xlsx` e o resultado de todas as consultas em `docs/resultado-consultas.txt`.

Uma das consultas mede a volatilidade, que é o desvio padrão da variação diária nos últimos 90 dias:

```
+--------+------+--------+-----------+
| codigo | dias | desvio | media_abs |
+--------+------+--------+-----------+
| ETH    |   91 |   3.13 |      2.11 |
| BTC    |   91 |   3.04 |      1.97 |
| EUR    |   61 |   1.65 |      0.88 |
| USD    |   61 |   1.65 |      0.92 |
+--------+------+--------+-----------+
```

Em média, o bitcoin e o ethereum andam mais que o dobro do dólar por dia, o que confirma que os limites de alerta precisavam ser diferentes.

Quando os primeiros alertas apareceram, achei que tinha algum erro no dado: o dólar caiu 4,55% em 05/10/2026 e subiu 9,19% em 26/10/2026. Conferi direto na API do Banco Central e os valores estão certos. As duas datas são o primeiro dia útil depois de cada turno da eleição, então o alerta funcionou como devia.

## O que aprendi

- Consumir API REST com a biblioteca padrão do Python e tratar os formatos de cada uma. O Banco Central manda data como texto `"11/12/2026"` e valor como texto. A CoinGecko manda o horário em milissegundos e repete o dia de hoje.
- Fazer carga incremental em vez de apagar e buscar tudo de novo, e usar `ON DUPLICATE KEY UPDATE` para o mesmo comando servir para inserir e atualizar.
- Funções de janela no MySQL (`LAG`, `AVG OVER`, `ROW_NUMBER`, `RANK`) para variação, média móvel e ranking.
- Lidar com dias que não existem: dólar não tem fim de semana, então a variação de 7 dias compara com o último dia útil antes da data.
- Gerar Excel com formatação condicional e gráfico pelo Python. O gráfico saiu vazio da primeira vez, porque os dados dele estavam em colunas escondidas e, por padrão, o gráfico ignora coluna escondida.
- Testar código que depende de internet usando `unittest.mock`.
- Deixar um programa rodando sozinho, com log em arquivo e histórico de execução, para saber o que aconteceu quando ninguém estava olhando.

As cotações servem só para estudo. O projeto não faz nenhuma recomendação de compra ou venda.
