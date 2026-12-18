"""Persistência administrativa com cliente Supabase simulado, sem I/O remoto."""

from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock
from uuid import UUID

from backend.saas_repository import RepositorioSaaS
from backend.session_store import SessoesServidor


class TestRepositorioSaaS(unittest.TestCase):
    def setUp(self):
        self.store = SessoesServidor()
        self.cliente = MagicMock()
        self.cliente.auth.get_session.return_value = SimpleNamespace(access_token="SIMULADO")
        self.cliente.auth.get_user.return_value.user = SimpleNamespace(id="uid-dono")
        self.dono = True
        self.resultado = None
        def rpc(nome, *args):
            resposta = MagicMock()
            resposta.execute.return_value.data = self.dono if nome == "sou_dono" else self.resultado
            return resposta
        self.cliente.rpc.side_effect = rpc
        self.sid = self.store.criar(self.cliente)
        self.repo = RepositorioSaaS(self.store, self.sid)

    def test_cadastro_transacional_por_rpc(self):
        uid = "10000000-0000-0000-0000-000000000001"
        chave = "30000000-0000-0000-0000-000000000001"
        self.resultado = uid
        self.assertEqual(self.repo.cadastrar_empresa(" Empresa ", " Pessoa ", " Cadastro ", chave), UUID(uid))
        self.cliente.rpc.assert_any_call("sou_dono")
        self.cliente.rpc.assert_any_call("saas_cadastrar_empresa", {
            "p_nome": "Empresa", "p_responsavel": "Pessoa", "p_justificativa": "Cadastro",
            "p_chave": chave})
        self.cliente.table.assert_not_called()

    def test_chave_invalida_nao_chama_rpc(self):
        with self.assertRaises(ValueError):
            self.repo.cadastrar_empresa("Empresa", "Pessoa", "Motivo", "sem-uuid")
        self.cliente.rpc.assert_not_called()

    def test_plano_valida_valor_antes_da_rpc(self):
        uid = "20000000-0000-0000-0000-000000000001"
        self.resultado = uid
        self.assertEqual(self.repo.criar_plano(" Mensal ", 1, "89.90", " Novo plano "), UUID(uid))
        self.cliente.rpc.assert_any_call("saas_criar_plano", {
            "p_nome": "Mensal", "p_meses": 1, "p_valor": "89.90", "p_justificativa": "Novo plano"})
        self.cliente.reset_mock()
        for valor in ("-1", "1.234", "NaN", "Infinity"):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                self.repo.criar_plano("Outro", 1, valor, "Justificativa")
        self.cliente.rpc.assert_not_called()

    def test_sem_dono_nao_ler_nem_escrever(self):
        self.dono = False
        with self.assertRaises(PermissionError):
            self.repo.listar()
        self.assertFalse(self.store.existe(self.sid))
        self.cliente.table.assert_not_called()
        with self.assertRaises(PermissionError):
            self.repo.cadastrar_empresa("Empresa", "Pessoa", "Motivo")

    def test_revogado_antes_da_operacao(self):
        self.store.revogar(self.sid)
        with self.assertRaises(PermissionError):
            self.repo.listar()
        self.cliente.table.assert_not_called()

    def test_listar_mantem_jwt_do_dono_e_limites(self):
        self.cliente.table.return_value.select.return_value.order.return_value.limit.return_value.execute.return_value.data = []
        self.cliente.table.return_value.select.return_value.order.return_value.execute.return_value.data = []
        resultado = self.repo.listar()
        self.assertEqual(resultado, {"empresas": [], "planos": [], "auditoria": []})
        self.cliente.table.assert_any_call("empresas")
        self.cliente.table.assert_any_call("planos")
        self.cliente.table.assert_any_call("auditoria_administrativa")


if __name__ == "__main__":
    unittest.main()
