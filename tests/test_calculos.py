import unittest
from datetime import date, timedelta

from cotacao.calculos import resumir, valor_em, variacao


def historico_de(valores, inicio=date(2026, 11, 2), pular_fim_de_semana=False):
    """Monta um histórico de teste com um valor por dia."""
    linhas, dia, anterior = [], inicio, None
    for valor in valores:
        while pular_fim_de_semana and dia.weekday() >= 5:
            dia += timedelta(days=1)
        var = None if anterior is None else round((valor / anterior - 1) * 100, 2)
        linhas.append({"data": dia, "valor": valor, "variacao_pct": var, "media_7": valor})
        anterior = valor
        dia += timedelta(days=1)
    return linhas


MOEDA = {"codigo": "USD", "nome": "Dólar americano", "limite_alerta": 1.00}


class TestVariacao(unittest.TestCase):
    def test_alta_e_queda(self):
        self.assertEqual(variacao(5.5, 5.0), 10.0)
        self.assertEqual(variacao(4.5, 5.0), -10.0)

    def test_sem_base_para_comparar(self):
        self.assertIsNone(variacao(5.0, None))
        self.assertIsNone(variacao(5.0, 0))


class TestValorEm(unittest.TestCase):
    def test_dia_sem_cotacao_usa_o_anterior(self):
        # 02/11/2026 é segunda. Pulando fim de semana, sábado 07/11 não existe
        hist = historico_de([5.0, 5.1, 5.2, 5.3, 5.4, 5.5], pular_fim_de_semana=True)
        self.assertEqual(valor_em(hist, date(2026, 11, 7)), 5.4)  # sexta

    def test_antes_do_primeiro_dia(self):
        hist = historico_de([5.0, 5.1])
        self.assertIsNone(valor_em(hist, date(2026, 10, 1)))


class TestResumo(unittest.TestCase):
    def test_variacao_de_7_dias(self):
        hist = historico_de([5.0] * 7 + [5.5])  # 8 dias, último sobe para 5,5
        r = resumir(MOEDA, hist)
        self.assertEqual(r["valor"], 5.5)
        self.assertEqual(r["var_7"], 10.0)
        self.assertEqual(r["var_dia"], 10.0)

    def test_alerta_quando_passa_do_limite(self):
        self.assertTrue(resumir(MOEDA, historico_de([5.0, 5.06]))["alerta"])   # +1,2%
        self.assertFalse(resumir(MOEDA, historico_de([5.0, 5.03]))["alerta"])  # +0,6%

    def test_alerta_vale_para_queda_tambem(self):
        self.assertTrue(resumir(MOEDA, historico_de([5.0, 4.9]))["alerta"])  # -2%

    def test_maximo_e_minimo_so_dos_ultimos_30_dias(self):
        valores = [9.0] + [5.0] * 40 + [5.2]  # o 9,0 ficou mais de 30 dias para trás
        r = resumir(MOEDA, historico_de(valores))
        self.assertEqual(r["max_30"], 5.2)
        self.assertEqual(r["min_30"], 5.0)

    def test_historico_vazio(self):
        self.assertIsNone(resumir(MOEDA, []))


if __name__ == "__main__":
    unittest.main()
