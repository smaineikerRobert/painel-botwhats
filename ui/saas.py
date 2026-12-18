"""Protótipo navegável do SaaS, restrito ao Dono autenticado."""

from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import streamlit as st

from backend.saas import Assinatura, exemplos, renovar, conceder_teste, situacao, vencimento_formatado


def _dados():
    if "saas_demo_empresas" not in st.session_state:
        st.session_state["saas_demo_empresas"] = exemplos(datetime.now(timezone.utc))
        st.session_state["saas_demo_auditoria"] = []
        st.session_state["saas_demo_precos"] = {"Mensal": Decimal("89.90"), "Semestral": Decimal("479.00"), "Anual": Decimal("899.00")}
        st.session_state["saas_demo_lidas"] = set()
    return st.session_state["saas_demo_empresas"]


def _registrar(ator, empresa, acao, motivo):
    st.session_state["saas_demo_auditoria"].append({
        "quando": datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC"),
        "ator": ator, "empresa": empresa, "ação": acao, "justificativa": motivo})


def painel_dono(identidade):
    # O gateway e a sessão validam sou_dono() em cada interação; esta checagem
    # impede renderização direta fora desse contexto. O protótipo não tem API de escrita.
    from ui.pages import identidade_atual
    if identidade_atual()["id"] != identidade["id"]:
        raise PermissionError("Identidade não confirmada.")
    from backend.supabase_client import carregar_configuracoes
    if carregar_configuracoes().get("BOTWHATS_SAAS_BACKEND", "demo").lower() == "remoto":
        from ui.saas_persistente import painel_persistente
        return painel_persistente(identidade)
    empresas = _dados()
    agora = datetime.now(timezone.utc)
    estados = [situacao(e["assinatura"], agora) for e in empresas]
    st.info("Protótipo local com dados fictícios. Mudanças ficam apenas nesta sessão e somem ao reiniciar o servidor. Nenhum cliente foi cobrado, convidado ou cadastrado no Supabase.")
    colunas = st.columns(4)
    indicadores = (("Empresas", len(empresas)), ("Ativas", sum(s in ("Ativa", "A vencer") for s in estados)),
                   ("Em teste", estados.count("Teste gratuito")), ("A vencer", estados.count("A vencer")),
                   ("Vencidas", estados.count("Vencida")), ("Bloqueadas", estados.count("Bloqueada")),
                   ("Pagamentos simulados", sum(e["pagamentos"] for e in empresas)), ("Recebido / pendente", "Sem dados reais"))
    for i, (rotulo, valor) in enumerate(indicadores):
        colunas[i % 4].metric(rotulo, valor)

    abas = st.tabs(["Empresas", "Cadastro", "Planos", "Pagamentos", "Auditoria", "Prévia do cliente"])
    with abas[0]:
        busca = st.text_input("Pesquisar empresa ou e-mail", key="saas_busca")
        filtro = st.selectbox("Situação", ["Todas", "Ativa", "A vencer", "Teste gratuito", "Vencida", "Bloqueada", "Aguardando ativação"], key="saas_filtro")
        ordem = st.selectbox("Ordenar por", ["Nome", "Vencimento"], key="saas_ordem")
        filtradas = [e for e in empresas if busca.casefold() in (e["nome"] + " " + e["email"]).casefold()
                     and (filtro == "Todas" or situacao(e["assinatura"], agora) == filtro)]
        filtradas.sort(key=(lambda e: e["nome"].casefold()) if ordem == "Nome" else
                       (lambda e: e["assinatura"].vencimento or datetime.max.replace(tzinfo=timezone.utc)))
        st.dataframe([{"Empresa": e["nome"], "E-mail": e["email"], "Plano": e["assinatura"].plano,
                       "Valor simulado": f'R$ {e["valor"]:.2f}', "Situação": situacao(e["assinatura"], agora),
                       "Vencimento (São Paulo)": vencimento_formatado(e["assinatura"])} for e in filtradas],
                     hide_index=True, width="stretch")
        if empresas:
            escolhido = st.selectbox("Gerenciar empresa", [e["nome"] for e in empresas], key="saas_escolhida")
            empresa = next(e for e in empresas if e["nome"] == escolhido)
            assinatura = empresa["assinatura"]
            st.caption(f'ID da empresa: {empresa["id"]} · Responsável: {empresa["responsavel"]} · Último pagamento: não disponível nesta prévia')
            plano = st.selectbox("Plano para próxima renovação", list(("Mensal", "Semestral", "Anual")),
                                 index=("Mensal", "Semestral", "Anual").index(assinatura.plano), key="saas_plano")
            motivo = st.text_input("Justificativa da operação", key="saas_motivo")
            a, b, c, d = st.columns(4)
            acao = None
            if a.button("Bloquear / desbloquear"):
                acao = "Desbloqueio" if assinatura.bloqueada else "Bloqueio"
                nova = replace(assinatura, bloqueada=not assinatura.bloqueada)
            if b.button("Conceder 24 h de teste"):
                acao, nova = "Teste gratuito", conceder_teste(assinatura, agora)
            if c.button("Renovar manualmente"):
                try:
                    nova = renovar(assinatura, agora, plano)
                    acao = "Renovação manual simulada"
                except ValueError as erro:
                    st.error(str(erro))
            if d.button("Cancelar assinatura"):
                acao, nova = "Cancelamento", replace(assinatura, cancelada=True)
            if acao:
                if not motivo.strip():
                    st.warning("Informe uma justificativa para registrar a operação.")
                else:
                    empresa["assinatura"] = nova
                    _registrar(identidade["id"], empresa["nome"], acao, motivo.strip()[:200])
                    st.rerun()
    with abas[1]:
        st.subheader("Nova empresa · simulação")
        with st.form("saas_cadastro"):
            nome = st.text_input("Nome da empresa")
            responsavel = st.text_input("Nome do responsável")
            email = st.text_input("E-mail de login")
            plano_novo = st.selectbox("Plano inicial", ["Mensal", "Semestral", "Anual"])
            valor = st.number_input("Valor contratado simulado (R$)", min_value=0.0, step=1.0)
            salvar = st.form_submit_button("Cadastrar na prévia")
        if salvar:
            if not nome.strip() or not responsavel.strip() or "@" not in email or any(e["email"].casefold() == email.casefold() for e in empresas):
                st.error("Preencha os dados e use um e-mail ainda não listado.")
            else:
                uid = uuid4()
                empresas.append({"id": uid, "nome": nome.strip()[:120], "responsavel": responsavel.strip()[:120],
                                 "email": email.strip()[:254], "assinatura": Assinatura(uid, plano_novo, agora),
                                 "valor": Decimal(str(valor)), "pagamentos": 0})
                _registrar(identidade["id"], nome.strip(), "Cadastro fictício", "Protótipo")
                st.success("Empresa criada apenas nesta prévia. Convite e redefinição de senha dependem do serviço Auth futuro.")
    with abas[2]:
        st.write("Mensal · 1 mês | Semestral · 6 meses | Anual · 12 meses | Teste · 24 horas")
        st.caption("Preços abaixo são fictícios e editáveis apenas nesta prévia. Mudanças de plano não fazem cobrança proporcional automática.")
        for nome_plano, preco in st.session_state["saas_demo_precos"].items():
            novo_preco = st.number_input(f"{nome_plano} · R$", min_value=0.0, value=float(preco), step=1.0, key=f"saas_preco_{nome_plano}")
            if st.button(f"Salvar preço {nome_plano}"):
                st.session_state["saas_demo_precos"][nome_plano] = Decimal(str(novo_preco))
                _registrar(identidade["id"], "Plataforma", f"Preço {nome_plano}", "Edição fictícia")
                st.success("Preço alterado somente nesta prévia.")
    with abas[3]:
        st.write("Cobranças Pix e recorrência aguardam integração e homologação do Mercado Pago. Comprovantes enviados por clientes não liberam acesso.")
        st.dataframe([{"Empresa": e["nome"], "Pagamentos confirmados fictícios": e["pagamentos"]} for e in empresas], hide_index=True, width="stretch")
    with abas[4]:
        st.dataframe(st.session_state["saas_demo_auditoria"], hide_index=True, width="stretch")
    with abas[5]:
        st.subheader("Portal do cliente · desenho navegável")
        cliente_demo = st.selectbox("Visualizar como empresa fictícia", [e["nome"] for e in empresas], key="saas_cliente_previa")
        registro = next(e for e in empresas if e["nome"] == cliente_demo)
        assinatura_demo = registro["assinatura"]
        areas = st.tabs(["Minha assinatura", "Regularização", "Notificações"])
        with areas[0]:
            st.metric("Situação", situacao(assinatura_demo, agora))
            st.write(f'Plano: {assinatura_demo.plano} · Vencimento: {vencimento_formatado(assinatura_demo)} (São Paulo)')
        with areas[1]:
            st.write("Nenhuma cobrança real disponível. Um futuro Pix será exibido aqui somente após a criação da cobrança pelo provedor.")
        with areas[2]:
            evento = f'{registro["id"]}:boas_vindas'
            st.write("Bem-vindo ao BotWhats · Exemplo de notificação interna")
            st.caption("Lida" if evento in st.session_state["saas_demo_lidas"] else "Não lida")
            if st.button("Marcar como lida", disabled=evento in st.session_state["saas_demo_lidas"]):
                st.session_state["saas_demo_lidas"].add(evento)
                st.rerun()
        st.info("O login de clientes e a leitura de dados reais dependem da aplicação da migração e de RLS. Esta prévia é visível apenas ao Dono.")
