"""Contratos locais de assinatura; nenhum teste acessa o Supabase."""
import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from backend.saas import Assinatura, adicionar_meses, acesso_contratado, conceder_teste, renovar, situacao

SP = ZoneInfo("America/Sao_Paulo")


def data(ano, mes, dia, hora=10):
    return datetime(ano, mes, dia, hora, tzinfo=SP)


class TestSaaS(unittest.TestCase):
    def test_meses_calendario_e_ano_bissexto(self):
        casos = [(data(2024, 1, 31), 1, (2024, 2, 29)),
                 (data(2025, 1, 31), 1, (2025, 2, 28)),
                 (data(2025, 8, 31), 1, (2025, 9, 30)),
                 (data(2025, 11, 30), 6, (2026, 5, 30)),
                 (data(2024, 2, 29), 12, (2025, 2, 28))]
        for inicio, meses, esperado in casos:
            with self.subTest(inicio=inicio, meses=meses):
                fim = adicionar_meses(inicio, meses).astimezone(SP)
                self.assertEqual((fim.year, fim.month, fim.day, fim.hour), (*esperado, 10))

    def test_renovacao_preserva_dia_base_e_dias_pagos(self):
        a = Assinatura(uuid4(), "Mensal", data(2024, 1, 31))
        a = renovar(a, data(2024, 1, 31))
        self.assertEqual(a.vencimento.astimezone(SP).day, 29)
        a = renovar(a, data(2024, 2, 10))
        self.assertEqual((a.vencimento.astimezone(SP).month, a.vencimento.astimezone(SP).day), (3, 31))

    def test_periodos_e_renovacao_vencida(self):
        for plano, mes in (("Mensal", 2), ("Semestral", 7), ("Anual", 1)):
            with self.subTest(plano=plano):
                a = renovar(Assinatura(uuid4(), plano, data(2025, 1, 5)), data(2025, 1, 5))
                self.assertEqual(a.vencimento.astimezone(SP).month, mes)
        antiga = renovar(Assinatura(uuid4(), "Mensal", data(2025, 1, 5)), data(2025, 1, 5))
        nova = renovar(antiga, data(2025, 3, 10))
        self.assertEqual((nova.vencimento.astimezone(SP).month, nova.vencimento.astimezone(SP).day), (4, 10))

    def test_vencimento_exclusivo_teste_e_bloqueio(self):
        inicio = data(2025, 1, 5)
        a = renovar(Assinatura(uuid4(), "Mensal", inicio), inicio)
        self.assertTrue(acesso_contratado(a, a.vencimento - timedelta(microseconds=1)))
        self.assertFalse(acesso_contratado(a, a.vencimento))
        teste = conceder_teste(a, a.vencimento)
        self.assertEqual(teste.vencimento, a.vencimento)
        self.assertTrue(acesso_contratado(teste, a.vencimento))
        self.assertFalse(acesso_contratado(teste, teste.teste_ate))
        self.assertEqual(conceder_teste(teste, a.vencimento - timedelta(hours=1)).teste_ate, teste.teste_ate)
        from dataclasses import replace
        self.assertEqual(situacao(replace(teste, bloqueada=True), a.vencimento), "Bloqueada")
        self.assertEqual(situacao(replace(teste, cancelada=True), a.vencimento), "Cancelada")

    def test_rejeita_datas_sem_fuso_e_plano_invalido(self):
        with self.assertRaises(ValueError):
            adicionar_meses(datetime(2025, 1, 1), 1)
        with self.assertRaises(ValueError):
            adicionar_meses(data(2025, 1, 31), 1, 0)
        with self.assertRaises(ValueError):
            renovar(Assinatura(uuid4(), "Mensal", data(2025, 1, 1)), data(2025, 1, 1), "Outro")

    def test_semestre_ano_bloqueio_e_desbloqueio(self):
        from dataclasses import replace
        inicio = data(2024, 8, 31)
        for plano, destino in (("Semestral", (2025, 2, 28)), ("Anual", (2025, 8, 31))):
            with self.subTest(plano=plano):
                a = renovar(Assinatura(uuid4(), plano, inicio), inicio)
                local = a.vencimento.astimezone(SP)
                self.assertEqual((local.year, local.month, local.day), destino)
                bloqueada = replace(a, bloqueada=True)
                self.assertFalse(acesso_contratado(bloqueada, inicio))
                desbloqueada = replace(bloqueada, bloqueada=False)
                self.assertEqual(desbloqueada.vencimento, a.vencimento)
                self.assertTrue(acesso_contratado(desbloqueada, inicio))


if __name__ == "__main__":
    unittest.main()
