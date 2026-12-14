# Testa a leitura das APIs sem acessar a internet: troco a função que faz a
# requisição por uma que devolve uma resposta pronta, igual à da API real.

import unittest
from datetime import date, datetime
from unittest.mock import patch
from urllib.error import URLError

from cotacao import fontes


def ms(ano, mes, dia, hora=0):
    return datetime(ano, mes, dia, hora).timestamp() * 1000


class TestBancoCentral(unittest.TestCase):
    @patch("cotacao.fontes.baixar_json")
    def test_converte_data_e_valor(self, baixar):
        baixar.return_value = [{"data": "10/12/2026", "valor": "5.7344"},
                               {"data": "11/12/2026", "valor": "5.7407"}]
        cotacoes = fontes.buscar_moeda("USD", date(2026, 12, 10), date(2026, 12, 11))
        self.assertEqual(cotacoes, [(date(2026, 12, 10), 5.7344), (date(2026, 12, 11), 5.7407)])
        self.assertIn("bcdata.sgs.1/", baixar.call_args[0][0])
        self.assertIn("dataInicial=10/12/2026", baixar.call_args[0][0])

    @patch("cotacao.fontes.baixar_json", return_value=[])
    def test_periodo_sem_cotacao(self, _):
        self.assertEqual(fontes.buscar_moeda("EUR", date(2026, 12, 12), date(2026, 12, 13)), [])


class TestCoinGecko(unittest.TestCase):
    @patch("cotacao.fontes.baixar_json")
    def test_fica_com_o_ultimo_preco_do_dia(self, baixar):
        baixar.return_value = {"prices": [
            [ms(2026, 12, 13), 273000.0],
            [ms(2026, 12, 14), 271000.0],
            [ms(2026, 12, 14, 15), 272500.0],  # preço de agora, mesmo dia
        ]}
        cotacoes = fontes.buscar_cripto("BTC", date(2026, 12, 13), hoje=date(2026, 12, 14))
        self.assertEqual(cotacoes, [(date(2026, 12, 13), 273000.0), (date(2026, 12, 14), 272500.0)])
        self.assertIn("days=2", baixar.call_args[0][0])

    @patch("cotacao.fontes.baixar_json")
    def test_descarta_dias_antes_do_inicio(self, baixar):
        baixar.return_value = {"prices": [[ms(2026, 12, 12), 1.0], [ms(2026, 12, 14), 2.0]]}
        cotacoes = fontes.buscar_cripto("ETH", date(2026, 12, 13), hoje=date(2026, 12, 14))
        self.assertEqual(cotacoes, [(date(2026, 12, 14), 2.0)])

    @patch("cotacao.fontes.baixar_json", return_value={"prices": []})
    def test_limite_de_365_dias(self, baixar):
        fontes.buscar_cripto("BTC", date(2020, 1, 1), hoje=date(2026, 12, 14))
        self.assertIn("days=365", baixar.call_args[0][0])


class TestTentativas(unittest.TestCase):
    @patch("cotacao.fontes.time.sleep")
    @patch("cotacao.fontes.urlopen", side_effect=URLError("sem internet"))
    def test_desiste_depois_de_3_tentativas(self, urlopen, sleep):
        with self.assertRaises(fontes.ErroFonte):
            fontes.baixar_json("https://exemplo")
        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_moeda_desconhecida(self):
        with self.assertRaises(ValueError):
            fontes.buscar("XYZ", date(2026, 12, 1))


if __name__ == "__main__":
    unittest.main()
