# Gera a planilha do relatório com openpyxl.

import math
from datetime import date, timedelta

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from cotacao.calculos import resumir

AZUL = "1F4E79"
CABECALHO = Font(bold=True, color="FFFFFF")
FUNDO_CABECALHO = PatternFill("solid", fgColor=AZUL)
VERDE = PatternFill("solid", fgColor="E2EFDA")
VERMELHO = PatternFill("solid", fgColor="FCE4D6")
AMARELO = PatternFill("solid", fgColor="FFF2CC")

# Quantos dias aparecem no gráfico de cada moeda
DIAS_GRAFICO = 90


def formato_valor(tipo):
    # dólar e euro com 4 casas, como o Banco Central publica; cripto com 2
    return 'R$ #,##0.0000' if tipo == "fiduciaria" else 'R$ #,##0.00'


def escrever_cabecalho(aba, titulos, linha=1):
    for coluna, titulo in enumerate(titulos, start=1):
        celula = aba.cell(row=linha, column=coluna, value=titulo)
        celula.font = CABECALHO
        celula.fill = FUNDO_CABECALHO
        celula.alignment = Alignment(horizontal="center")


def ajustar_larguras(aba, larguras):
    for coluna, largura in enumerate(larguras, start=1):
        aba.column_dimensions[get_column_letter(coluna)].width = largura
    # na hora de imprimir ou salvar em PDF, a aba cabe na largura da folha
    aba.page_setup.orientation = "landscape"
    aba.sheet_properties.pageSetUpPr.fitToPage = True
    aba.page_setup.fitToWidth = 1
    aba.page_setup.fitToHeight = 0


def pct(valor):
    # o Excel trabalha porcentagem como fração: 1,5% é 0,015
    return None if valor is None else valor / 100


def colorir_variacao(aba, intervalo):
    aba.conditional_formatting.add(intervalo, CellIsRule(operator="greaterThan", formula=["0"], fill=VERDE))
    aba.conditional_formatting.add(intervalo, CellIsRule(operator="lessThan", formula=["0"], fill=VERMELHO))


def aba_resumo(livro, moedas, historicos, gerado_em):
    aba = livro.active
    aba.title = "Resumo"
    aba["A1"] = "Cotações em reais"
    aba["A1"].font = Font(bold=True, size=14, color=AZUL)
    aba["A2"] = f"Gerado em {gerado_em:%d/%m/%Y %H:%M}. Fontes: Banco Central (dólar e euro) e CoinGecko (cripto)."
    aba["A2"].font = Font(italic=True, color="555555")

    titulos = ["Moeda", "Nome", "Última data", "Valor", "Var. dia", "Var. 7 dias",
               "Var. 30 dias", "Máx. 30 dias", "Mín. 30 dias", "Alerta"]
    escrever_cabecalho(aba, titulos, linha=4)

    linha = 5
    for moeda in moedas:
        r = resumir(moeda, historicos[moeda["codigo"]])
        if r is None:
            continue
        formato = formato_valor(moeda["tipo"])
        valores = [r["codigo"], r["nome"], r["data"], r["valor"], pct(r["var_dia"]),
                   pct(r["var_7"]), pct(r["var_30"]), r["max_30"], r["min_30"],
                   "sim" if r["alerta"] else ""]
        for coluna, valor in enumerate(valores, start=1):
            aba.cell(row=linha, column=coluna, value=valor)
        aba.cell(row=linha, column=3).number_format = "dd/mm/yyyy"
        for coluna in (4, 8, 9):
            aba.cell(row=linha, column=coluna).number_format = formato
        for coluna in (5, 6, 7):
            aba.cell(row=linha, column=coluna).number_format = "+0.00%;-0.00%;0.00%"
        if r["alerta"]:
            aba.cell(row=linha, column=10).fill = AMARELO
        linha += 1

    colorir_variacao(aba, f"E5:G{linha - 1}")
    aba["A" + str(linha + 1)] = ("Alerta: a variação do último dia passou do limite da moeda "
                                 "(1% para dólar e euro, 4% para bitcoin, 5% para ethereum).")
    aba["A" + str(linha + 1)].font = Font(italic=True, color="555555")
    ajustar_larguras(aba, [8, 17, 12, 15, 10, 11, 12, 15, 15, 8])
    aba.freeze_panes = "A5"


def aba_moeda(livro, moeda, historico):
    aba = livro.create_sheet(moeda["codigo"])
    escrever_cabecalho(aba, ["Data", "Valor", "Variação", "Média 7"])
    formato = formato_valor(moeda["tipo"])

    # mais recente em cima, que é o que a gente quer ver primeiro
    for i, linha in enumerate(reversed(historico), start=2):
        aba.cell(row=i, column=1, value=linha["data"]).number_format = "dd/mm/yyyy"
        aba.cell(row=i, column=2, value=linha["valor"]).number_format = formato
        aba.cell(row=i, column=3, value=pct(linha["variacao_pct"])).number_format = "+0.00%;-0.00%;0.00%"
        aba.cell(row=i, column=4, value=linha["media_7"]).number_format = formato
    ultima = len(historico) + 1
    colorir_variacao(aba, f"C2:C{ultima}")
    ajustar_larguras(aba, [12, 15, 11, 15])
    aba.freeze_panes = "A2"

    # O gráfico precisa dos dados em ordem crescente de data, então escrevo
    # os últimos 90 dias numa área auxiliar ao lado (colunas G a I).
    recorte = [l for l in historico if l["data"] > historico[-1]["data"] - timedelta(days=DIAS_GRAFICO)]
    aba["G1"], aba["H1"], aba["I1"] = "Data", "Valor", "Média 7"
    for i, linha in enumerate(recorte, start=2):
        aba.cell(row=i, column=7, value=linha["data"]).number_format = "dd/mm"
        aba.cell(row=i, column=8, value=linha["valor"])
        aba.cell(row=i, column=9, value=linha["media_7"])
    for coluna in "GHI":
        aba.column_dimensions[coluna].hidden = True

    grafico = LineChart()
    grafico.title = f"{moeda['nome']}: últimos {DIAS_GRAFICO} dias"
    grafico.y_axis.title = "R$"
    grafico.y_axis.numFmt = "#,##0.00"
    grafico.x_axis.number_format = "dd/mm"
    grafico.height, grafico.width = 9, 20
    # as colunas de apoio estão escondidas e, por padrão, o gráfico ignora
    # dado escondido, então aviso que é para usar mesmo assim
    grafico.visible_cells_only = False
    # o eixo começando no zero deixa a linha quase reta; começo um pouco
    # abaixo do menor valor para a variação aparecer
    menor = min(min(l["valor"], l["media_7"]) for l in recorte)
    maior = max(max(l["valor"], l["media_7"]) for l in recorte)
    # arredondo os limites para um número "redondo" na escala da moeda
    # (0,1 para o dólar, 10.000 para o bitcoin), senão o eixo mostra 424.774,79
    passo = 10 ** math.floor(math.log10((maior - menor) / 2))
    grafico.y_axis.scaling.min = math.floor(menor / passo) * passo
    grafico.y_axis.scaling.max = math.ceil(maior / passo) * passo
    grafico.x_axis.delete = False
    grafico.y_axis.delete = False
    grafico.legend.position = "b"
    fim = len(recorte) + 1
    grafico.add_data(Reference(aba, min_col=8, max_col=9, min_row=1, max_row=fim), titles_from_data=True)
    grafico.set_categories(Reference(aba, min_col=7, min_row=2, max_row=fim))
    for serie in grafico.series:
        serie.smooth = False  # linha reta entre os pontos, sem arredondar
    grafico.series[1].graphicalProperties.line.dashStyle = "dash"
    aba.add_chart(grafico, "F2")


def aba_alertas(livro, lista, moedas):
    aba = livro.create_sheet("Alertas")
    escrever_cabecalho(aba, ["Data", "Moeda", "Nome", "Valor", "Variação", "Limite"])
    tipos = {m["codigo"]: m["tipo"] for m in moedas}
    for i, a in enumerate(lista, start=2):
        aba.cell(row=i, column=1, value=a["data"]).number_format = "dd/mm/yyyy"
        aba.cell(row=i, column=2, value=a["codigo"])
        aba.cell(row=i, column=3, value=a["nome"])
        aba.cell(row=i, column=4, value=float(a["valor"])).number_format = formato_valor(tipos[a["codigo"]])
        aba.cell(row=i, column=5, value=pct(float(a["variacao_pct"]))).number_format = "+0.00%;-0.00%"
        aba.cell(row=i, column=6, value=pct(float(a["limite_alerta"]))).number_format = "0.00%"
    if not lista:
        aba["A2"] = "Nenhuma variação acima do limite no período."
    colorir_variacao(aba, f"E2:E{max(len(lista) + 1, 2)}")
    ajustar_larguras(aba, [13, 9, 17, 15, 10, 8])
    aba.freeze_panes = "A2"


def aba_execucoes(livro, execucoes):
    aba = livro.create_sheet("Execuções")
    escrever_cabecalho(aba, ["Início", "Fim", "Status", "Novas", "Atualizadas", "Mensagem"])
    for i, e in enumerate(execucoes, start=2):
        aba.cell(row=i, column=1, value=e["inicio"]).number_format = "dd/mm/yyyy hh:mm:ss"
        aba.cell(row=i, column=2, value=e["fim"]).number_format = "dd/mm/yyyy hh:mm:ss"
        aba.cell(row=i, column=3, value=e["status"])
        aba.cell(row=i, column=4, value=e["linhas_novas"])
        aba.cell(row=i, column=5, value=e["linhas_atualizadas"])
        aba.cell(row=i, column=6, value=e["mensagem"])
        if e["status"] == "erro":
            aba.cell(row=i, column=3).fill = VERMELHO
    ajustar_larguras(aba, [19, 19, 8, 8, 11, 60])


def gerar(caminho, moedas, historicos, alertas, execucoes, gerado_em, dias_alerta=90):
    livro = Workbook()
    aba_resumo(livro, moedas, historicos, gerado_em)
    for moeda in moedas:
        if historicos[moeda["codigo"]]:
            aba_moeda(livro, moeda, historicos[moeda["codigo"]])
    aba_alertas(livro, alertas, moedas)
    aba_execucoes(livro, execucoes)
    livro.save(caminho)
    return caminho


def inicio_alertas(hoje=None, dias=90):
    return (hoje or date.today()) - timedelta(days=dias)
