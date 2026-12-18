"""Estado temporário do fluxo PKCE de recuperação, somente em memória."""

from dataclasses import dataclass
import secrets
import threading
import time

from backend.supabase_client import carregar_configuracoes
from supabase import create_client, ClientOptions


def criar_cliente_recuperacao():
    config = carregar_configuracoes()
    url = config.get("SUPABASE_URL")
    chave = config.get("SUPABASE_PUBLISHABLE_KEY")
    if not url or not chave:
        raise RuntimeError("Configuração Supabase incompleta.")
    return create_client(url, chave, options=ClientOptions(
        auto_refresh_token=False, flow_type="pkce"))


@dataclass(repr=False)
class Pendente:
    cliente: object
    vence: float


class Recuperacoes:
    def __init__(self, relogio=time.monotonic, capacidade=256):
        self.relogio = relogio
        self.capacidade = capacidade
        self._pedidos = {}
        self._trocas = {}
        self._limites = {}
        self._lock = threading.RLock()

    def _limpar(self):
        agora = self.relogio()
        self._pedidos = {k: v for k, v in self._pedidos.items() if v.vence > agora}
        self._trocas = {k: v for k, v in self._trocas.items() if v.vence > agora}
        self._limites = {k: v for k, v in self._limites.items() if v > agora}

    def limitado(self, chave):
        """Restringe pedidos por origem e e-mail sem persistir ambos em claro."""
        with self._lock:
            self._limpar()
            if chave in self._limites:
                return True
            if len(self._limites) >= self.capacidade * 16:
                return True
            self._limites[chave] = self.relogio() + 60
            return False

    def reservar(self, cliente):
        with self._lock:
            self._limpar()
            if len(self._pedidos) >= self.capacidade:
                raise RuntimeError("Limite temporário de recuperações.")
            estado = secrets.token_urlsafe(32)
            self._pedidos[estado] = Pendente(cliente, self.relogio() + 15 * 60)
            return estado

    def descartar_pedido(self, estado):
        with self._lock:
            return self._pedidos.pop(estado, None)

    def trocar(self, estado):
        with self._lock:
            self._limpar()
            pendente = self._pedidos.pop(estado, None)
            return pendente.cliente if pendente else None

    def iniciar_troca(self, cliente):
        with self._lock:
            self._limpar()
            if len(self._trocas) >= self.capacidade:
                raise RuntimeError("Limite temporário de recuperações.")
            token = secrets.token_urlsafe(32)
            self._trocas[token] = Pendente(cliente, self.relogio() + 10 * 60)
            return token

    def obter_troca(self, token):
        with self._lock:
            self._limpar()
            pendente = self._trocas.get(token)
            return pendente.cliente if pendente else None

    def encerrar_troca(self, token):
        with self._lock:
            return self._trocas.pop(token, None)
