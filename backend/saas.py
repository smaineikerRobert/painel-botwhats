"""Regras puras de assinaturas. Sem I/O, cobrança ou acesso ao Supabase."""

from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
PERIODOS = {"Mensal": 1, "Semestral": 6, "Anual": 12}


def instante(valor):
    if valor.tzinfo is None or valor.utcoffset() is None:
        raise ValueError("Use um instante com fuso horário.")
    return valor.astimezone(timezone.utc)


def adicionar_meses(base, meses, dia_base=None):
    """Avança meses preservando o dia contratual, inclusive após fevereiro."""
    base = instante(base).astimezone(SAO_PAULO)
    dia = base.day if dia_base is None else dia_base
    if not 1 <= dia <= 31 or meses < 1:
        raise ValueError("Período ou dia-base inválido.")
    total = base.year * 12 + base.month - 1 + meses
    ano, mes_zero = divmod(total, 12)
    mes = mes_zero + 1
    return base.replace(year=ano, month=mes, day=min(dia, monthrange(ano, mes)[1])).astimezone(timezone.utc)


@dataclass(frozen=True)
class Assinatura:
    empresa_id: UUID
    plano: str
    inicio: datetime
    vencimento: datetime | None = None
    dia_base: int | None = None
    bloqueada: bool = False
    cancelada: bool = False
    teste_ate: datetime | None = None


def renovar(assinatura, confirmado_em, plano=None):
    confirmado_em = instante(confirmado_em)
    plano = plano or assinatura.plano
    if plano not in PERIODOS:
        raise ValueError("Plano inválido.")
    if assinatura.cancelada:
        raise ValueError("Assinatura cancelada exige nova contratação.")
    vigente = assinatura.vencimento is not None and instante(assinatura.vencimento) > confirmado_em
    base = instante(assinatura.vencimento) if vigente else confirmado_em
    # Uma nova contratação após expiração estabelece uma nova data-base.
    dia = assinatura.dia_base if vigente else base.astimezone(SAO_PAULO).day
    return replace(assinatura, plano=plano, inicio=assinatura.inicio if vigente else confirmado_em,
                   vencimento=adicionar_meses(base, PERIODOS[plano], dia), dia_base=dia)


def conceder_teste(assinatura, agora):
    agora = instante(agora)
    limite = agora + timedelta(hours=24)
    # Uma concessão repetida não reduz um teste em andamento.
    return replace(assinatura, teste_ate=max(limite, instante(assinatura.teste_ate))
                   if assinatura.teste_ate else limite)


def situacao(assinatura, agora, antecedencia=10):
    agora = instante(agora)
    if assinatura.bloqueada:
        return "Bloqueada"
    if assinatura.cancelada:
        return "Cancelada"
    if assinatura.vencimento and agora < instante(assinatura.vencimento):
        faltam = instante(assinatura.vencimento) - agora
        return "A vencer" if faltam <= timedelta(days=antecedencia) else "Ativa"
    if assinatura.teste_ate and agora < instante(assinatura.teste_ate):
        return "Teste gratuito"
    return "Vencida" if assinatura.vencimento or assinatura.teste_ate else "Aguardando ativação"


def acesso_contratado(assinatura, agora):
    return situacao(assinatura, agora) in ("Ativa", "A vencer", "Teste gratuito")


def vencimento_formatado(assinatura):
    if not assinatura.vencimento:
        return "—"
    return instante(assinatura.vencimento).astimezone(SAO_PAULO).strftime("%d/%m/%Y %H:%M")


def exemplos(agora):
    """Amostra determinística, exclusivamente fictícia."""
    agora = instante(agora)
    nomes = ("Aurora Café", "Maré Studio", "Ipê Ateliê", "Vento Comércio", "Jardim Saúde", "Nuvem Educação")
    planos = ("Mensal", "Semestral", "Anual", "Mensal", "Mensal", "Anual")
    deslocamentos = (24, 7, -3, 42, 0, 18)
    empresas = []
    for i, (nome, plano, dias) in enumerate(zip(nomes, planos, deslocamentos), 1):
        empresa_id = UUID(int=i)
        assinatura = Assinatura(empresa_id, plano, agora - timedelta(days=40),
            agora + timedelta(days=dias) if i != 5 else None,
            bloqueada=i == 4, teste_ate=agora + timedelta(hours=18) if i == 5 else None)
        empresas.append({"id": empresa_id, "nome": nome, "responsavel": f"Responsável {i}",
                         "email": f"cliente{i}@example.invalid", "assinatura": assinatura,
                         "valor": Decimal("89.90") * i, "pagamentos": 1 if i in (1, 2, 3) else 0})
    return empresas
