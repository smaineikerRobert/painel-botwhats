"""Recuperação de senha via PKCE com Supabase simulado."""

import re
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from starlette.applications import Starlette
from starlette.responses import Response
from starlette.routing import Route
from starlette.testclient import TestClient
from supabase_auth.errors import AuthApiError, AuthRetryableError

from backend.gateway import ConfigGateway, criar_gateway
from backend.password_recovery import Recuperacoes
from backend.session_store import SessoesServidor


class TestRecuperacao(unittest.TestCase):
    def setUp(self):
        self.config = ConfigGateway("https://bot.test")
        self.cliente = MagicMock()
        self.cliente.auth.exchange_code_for_session.return_value = SimpleNamespace(
            user=SimpleNamespace(id="uid-simulado"), session=object())
        self.fabrica_patch = patch("backend.gateway.criar_cliente_recuperacao", return_value=self.cliente)
        self.fabrica = self.fabrica_patch.start()
        self.addCleanup(self.fabrica_patch.stop)

        async def painel(request):
            return Response("painel")

        app = criar_gateway(self.config, SessoesServidor(), MagicMock(),
                            Starlette(routes=[Route("/", painel)]), Recuperacoes())
        self.http = TestClient(app, base_url=self.config.origem, follow_redirects=False)
        self.http.__enter__()
        self.addCleanup(self.http.__exit__, None, None, None)

    def csrf(self, caminho):
        resposta = self.http.get(caminho)
        self.assertEqual(resposta.status_code, 200)
        return re.search(r'name="csrf" value="([A-Za-z0-9_.-]+)"', resposta.text).group(1)

    def solicitar(self, email="dono@teste.invalid"):
        csrf = self.csrf("/auth/recover")
        return self.http.post("/auth/recover", data={"csrf": csrf, "email": email},
                              headers={"origin": self.config.origem})

    def callback(self):
        destino = self.cliente.auth.reset_password_for_email.call_args.args[1]["redirect_to"]
        estado = parse_qs(urlsplit(destino).query)["state"][0]
        return self.http.get(f"/auth/recover/confirm?state={estado}&code=CODIGO_SIMULADO")

    def test_fluxo_completo_sem_login_automatico(self):
        self.assertIn("Esqueci minha senha", self.http.get("/auth/login").text)
        resposta = self.solicitar()
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Se houver uma conta", resposta.text)
        self.cliente.auth.reset_password_for_email.assert_called_once()
        self.assertEqual(self.cliente.auth.reset_password_for_email.call_args.args[0], "dono@teste.invalid")
        callback = self.callback()
        self.assertEqual(callback.status_code, 303)
        self.assertEqual(callback.headers["location"], "/auth/recover/new")
        self.assertEqual(callback.headers["referrer-policy"], "no-referrer")
        self.assertNotIn("CODIGO_SIMULADO", callback.headers["location"])
        self.assertIn("HttpOnly", callback.headers["set-cookie"])
        self.assertIn("SameSite=lax", callback.headers["set-cookie"])
        self.cliente.auth.exchange_code_for_session.assert_called_once_with({"auth_code": "CODIGO_SIMULADO"})
        csrf = self.csrf("/auth/recover/new")
        senha = "NovaSenhaSegura123!"
        final = self.http.post("/auth/recover/new", data={"csrf": csrf, "senha": senha,
            "confirmacao": senha}, headers={"origin": self.config.origem})
        self.assertEqual(final.status_code, 303)
        self.assertEqual(final.headers["location"], "/auth/login?reset=1")
        self.cliente.auth.update_user.assert_called_once_with({"password": senha})
        self.assertNotIn(self.config.cookie, final.cookies)
        self.assertIn("Senha atualizada", self.http.get("/auth/login?reset=1").text)
        self.assertEqual(self.http.get("/auth/recover/new").status_code, 303)

    def test_csrf_origem_e_confirmacao(self):
        self.assertEqual(self.http.post("/auth/recover", data={"email": "a@b.test"},
            headers={"origin": self.config.origem}).status_code, 403)
        self.assertEqual(self.http.post("/auth/recover", data={"email": "a@b.test"},
            headers={"origin": "https://outro.test"}).status_code, 403)
        self.fabrica.assert_not_called()
        self.solicitar()
        self.callback()
        csrf = self.csrf("/auth/recover/new")
        self.assertEqual(self.http.post("/auth/recover/new", data={"csrf": csrf,
            "senha": "NovaSenhaSegura123!", "confirmacao": "diferente"},
            headers={"origin": self.config.origem}).status_code, 400)
        self.cliente.auth.update_user.assert_not_called()

    def test_link_invalido_repetido_e_sem_vazamento(self):
        self.solicitar()
        self.assertEqual(self.callback().status_code, 303)
        self.assertEqual(self.callback().headers["location"], "/auth/recover?invalid=1")
        self.cliente.auth.exchange_code_for_session.assert_called_once()

    def test_resposta_uniforme_e_limite_local(self):
        self.cliente.auth.reset_password_for_email.side_effect = RuntimeError("SEGREDO_SIMULADO")
        primeira = self.solicitar()
        segunda = self.solicitar()
        self.assertEqual(primeira.status_code, 503)
        self.assertIn("Serviço de recuperação indisponível", primeira.text)
        self.assertIn("Se houver uma conta", segunda.text)
        self.assertNotIn("SEGREDO_SIMULADO", primeira.text + segunda.text)
        self.cliente.auth.reset_password_for_email.assert_called_once()

    def test_falha_de_rede_e_conta_desconhecida(self):
        self.cliente.auth.reset_password_for_email.side_effect = AuthRetryableError("URL_PRIVADA", 0)
        indisponivel = self.solicitar("um@teste.invalid")
        self.assertEqual(indisponivel.status_code, 503)
        self.assertNotIn("URL_PRIVADA", indisponivel.text)
        self.cliente.auth.reset_password_for_email.side_effect = AuthApiError("Conta desconhecida", 404, None)
        uniforme = self.solicitar("outro@teste.invalid")
        self.assertEqual(uniforme.status_code, 200)
        self.assertIn("Se houver uma conta", uniforme.text)
        self.assertNotIn("Conta desconhecida", uniforme.text)


if __name__ == "__main__":
    unittest.main()
