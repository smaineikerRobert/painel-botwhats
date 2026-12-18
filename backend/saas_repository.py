"""Acesso administrativo ao SaaS pelo JWT do Dono, sem chave privilegiada."""

from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4


def texto_curto(valor, limite, rotulo):
    if not isinstance(valor, str):
        raise ValueError(f"{rotulo} inválido.")
    valor = valor.strip()
    if not 1 <= len(valor) <= limite or any(ord(c) < 32 for c in valor):
        raise ValueError(f"{rotulo} deve ter de 1 a {limite} caracteres.")
    return valor


class RepositorioSaaS:
    def __init__(self, sessoes, sid):
        self.sessoes = sessoes
        self.sid = sid

    def _executar(self, operacao):
        return self.sessoes.executar_dono(self.sid, operacao)

    def listar(self):
        def consultar(cliente):
            empresas = cliente.table("empresas").select(
                "id,nome,responsavel,bloqueada,criada_em,assinaturas(id,plano_id,inicio_em,vencimento_em,estado_contratual,estado_financeiro)"
            ).order("nome").limit(500).execute().data
            planos = cliente.table("planos").select("id,nome,meses,valor,ativo").order("nome").limit(100).execute().data
            auditoria = cliente.table("auditoria_administrativa").select(
                "empresa_id,ator_id,acao,justificativa,criada_em"
            ).order("criada_em", desc=True).limit(100).execute().data
            return {"empresas": empresas or [], "planos": planos or [], "auditoria": auditoria or []}
        return self._executar(consultar)

    def cadastrar_empresa(self, nome, responsavel, justificativa, chave_cadastro=None):
        nome = texto_curto(nome, 120, "Nome da empresa")
        responsavel = texto_curto(responsavel, 120, "Responsável")
        justificativa = texto_curto(justificativa, 200, "Justificativa")
        try:
            chave = UUID(str(chave_cadastro)) if chave_cadastro is not None else uuid4()
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Chave de cadastro inválida.") from None
        def cadastrar(cliente):
            resposta = cliente.rpc("saas_cadastrar_empresa", {
                "p_nome": nome, "p_responsavel": responsavel,
                "p_justificativa": justificativa, "p_chave": str(chave),
            }).execute()
            return UUID(str(resposta.data))
        return self._executar(cadastrar)

    def criar_plano(self, nome, meses, valor, justificativa):
        nome = texto_curto(nome, 80, "Nome do plano")
        justificativa = texto_curto(justificativa, 200, "Justificativa")
        if meses not in (1, 6, 12):
            raise ValueError("Período do plano inválido.")
        try:
            preco = Decimal(str(valor))
        except (InvalidOperation, ValueError):
            raise ValueError("Valor inválido.") from None
        if not preco.is_finite() or preco < 0 or preco.as_tuple().exponent < -2:
            raise ValueError("Valor deve ser não negativo, com até duas casas decimais.")
        def cadastrar(cliente):
            resposta = cliente.rpc("saas_criar_plano", {
                "p_nome": nome, "p_meses": meses, "p_valor": str(preco),
                "p_justificativa": justificativa,
            }).execute()
            return UUID(str(resposta.data))
        return self._executar(cadastrar)
