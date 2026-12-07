"""Inspeção estrutural local; execução real de RLS exige PostgreSQL descartável."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestPropostaSQL(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "database/004_saas_PROPOSTA.sql").read_text(encoding="utf-8").lower()

    def test_sem_grants_de_escrita_comercial_direta(self):
        self.assertNotIn("grant update on public.assinaturas", self.sql)
        self.assertNotIn("grant insert on public.pagamentos", self.sql)
        self.assertNotIn("grant update on public.usuarios_empresas", self.sql)
        self.assertNotIn("grant update on public.notificacoes", self.sql)

    def test_funcao_de_vinculo_fora_do_esquema_publico(self):
        self.assertIn("create function saas_private.empresa_vinculada", self.sql)
        self.assertNotIn("create function public.saas_empresa_vinculada", self.sql)

    def test_rls_e_marcacao_individual(self):
        self.assertIn("alter table public.%i enable row level security", self.sql)
        self.assertIn("create table public.notificacoes_lidas", self.sql)
        self.assertIn("grant insert (notificacao_id, usuario_id)", self.sql)
        self.assertIn("usuario_id = (select auth.uid())", self.sql)


if __name__ == "__main__":
    unittest.main()
