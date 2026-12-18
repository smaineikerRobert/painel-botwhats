"""Primeira fatia persistente: empresas, assinaturas pendentes e planos."""

from datetime import datetime
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

import streamlit as st

from backend import session_runtime
from backend.saas_repository import RepositorioSaaS
from ui.pages import identidade_atual

SP = ZoneInfo("America/Sao_Paulo")


def _data(valor):
    if not valor:
        return "—"
    try:
        return datetime.fromisoformat(valor.replace("Z", "+00:00")).astimezone(SP).strftime("%d/%m/%Y %H:%M")
    except (ValueError, AttributeError):
        return "Data indisponível"


def _assinatura(empresa):
    valor = empresa.get("assinaturas")
    if isinstance(valor, list):
        return valor[0] if valor else {}
    return valor if isinstance(valor, dict) else {}


def painel_persistente(identidade):
    sid = st.context.headers.get("x-botwhats-session", "")
    if not sid or session_runtime.sessoes is None or identidade_atual()["id"] != identidade["id"]:
        raise PermissionError("Sessão do Dono não confirmada.")
    repo = RepositorioSaaS(session_runtime.sessoes, sid)
    st.info("Modo persistente: cadastros são gravados no Supabase. Empresas novas ficam aguardando ativação; este fluxo não cria usuário Auth nem envia convite.")
    try:
        dados = repo.listar()
    except PermissionError:
        st.error("Sua permissão de Dono não pôde ser confirmada. Entre novamente.")
        st.stop()
    except Exception:
        st.error("Não foi possível ler as tabelas SaaS. Confirme a implantação das migrações 004 e 005 e a permissão da conta.")
        st.stop()

    empresas, planos = dados["empresas"], dados["planos"]
    a, b, c = st.columns(3)
    a.metric("Empresas", len(empresas))
    b.metric("Assinaturas pendentes", sum(
        _assinatura(e).get("estado_contratual") == "aguardando" for e in empresas))
    c.metric("Planos cadastrados", len(planos))
    abas = st.tabs(["Empresas", "Cadastrar empresa", "Planos", "Auditoria"])
    with abas[0]:
        busca = st.text_input("Pesquisar empresa", key="saas_real_busca").casefold()
        linhas = []
        for empresa in empresas:
            if busca not in empresa["nome"].casefold():
                continue
            assinatura = _assinatura(empresa)
            linhas.append({
                "ID": empresa["id"], "Empresa": empresa["nome"],
                "Responsável": empresa["responsavel"],
                "Situação contratual": assinatura.get("estado_contratual", "Sem assinatura"),
                "Vencimento (São Paulo)": _data(assinatura.get("vencimento_em")),
                "Bloqueada": bool(empresa.get("bloqueada")),
            })
        st.dataframe(linhas, hide_index=True, width="stretch")
        st.caption("A consulta exibe até 500 empresas. Ativação, renovação e convite de usuário exigem transações e regras próprias.")
    with abas[1]:
        if st.session_state.get("saas_real_chave_uid") != identidade["id"]:
            st.session_state["saas_real_chave_uid"] = identidade["id"]
            st.session_state["saas_real_chave_cadastro"] = str(uuid4())
        if "saas_real_chave_cadastro" not in st.session_state:
            st.session_state["saas_real_chave_cadastro"] = str(uuid4())
        with st.form("saas_real_empresa"):
            nome = st.text_input("Nome da empresa", max_chars=120)
            responsavel = st.text_input("Responsável", max_chars=120)
            justificativa = st.text_input("Justificativa", max_chars=200)
            enviar = st.form_submit_button("Cadastrar empresa", type="primary")
        if enviar:
            try:
                novo_id = repo.cadastrar_empresa(
                    nome, responsavel, justificativa,
                    st.session_state["saas_real_chave_cadastro"])
                st.session_state["saas_real_chave_cadastro"] = str(uuid4())
                st.success(f"Empresa cadastrada com assinatura pendente. ID: {novo_id}")
            except ValueError as erro:
                st.error(str(erro))
            except PermissionError:
                st.error("Permissão de Dono não confirmada.")
            except Exception:
                st.error("Cadastro não confirmado. Confira a migração e tente novamente com os mesmos dados; a chave desta tentativa será reutilizada.")
    with abas[2]:
        st.dataframe([{"Nome": p["nome"], "Meses": p["meses"], "Valor": f'R$ {Decimal(str(p["valor"])):.2f}',
                       "Ativo": p["ativo"]} for p in planos], hide_index=True, width="stretch")
        with st.form("saas_real_plano"):
            nome_plano = st.text_input("Nome do plano", max_chars=80)
            meses = st.selectbox("Período em meses", [1, 6, 12])
            valor = st.number_input("Valor (R$)", min_value=0.0, step=1.0)
            motivo = st.text_input("Justificativa do plano", max_chars=200)
            criar = st.form_submit_button("Criar plano")
        if criar:
            try:
                novo_id = repo.criar_plano(nome_plano, meses, valor, motivo)
                st.success(f"Plano cadastrado. ID: {novo_id}")
            except ValueError as erro:
                st.error(str(erro))
            except PermissionError:
                st.error("Permissão de Dono não confirmada.")
            except Exception:
                st.error("Plano não cadastrado. Confira a lista antes de reenviar.")
    with abas[3]:
        st.dataframe([{
            "Quando (São Paulo)": _data(a.get("criada_em")), "Empresa": a.get("empresa_id") or "—",
            "Ator": a.get("ator_id"), "Ação": a.get("acao"), "Justificativa": a.get("justificativa")}
            for a in dados["auditoria"]], hide_index=True, width="stretch")
        st.caption("Mostrando até 100 eventos mais recentes.")
