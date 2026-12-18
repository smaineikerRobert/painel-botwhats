# BotWhats SaaS — especificação e homologação local

Estado: proposta local na branch `desenvolvimento-saas`. Nenhuma migração remota, cobrança, convite, e-mail ou publicação foi executada.

## Arquitetura encontrada

- `iniciar.py` serve o Streamlit atrás de `backend/gateway.py` (Starlette/ASGI). O gateway valida origem, cookies HttpOnly e sessão opaca, inclusive WebSocket.
- `backend/session_store.py` conserva os tokens Supabase somente na memória do servidor. `backend/auth.py` consulta `get_user` e `sou_dono()` em cada validação. A implementação SQL remota de `sou_dono()` não está neste repositório e precisa ser auditada antes da migração.
- `app.py` chama `proteger_painel()` antes das páginas. O painel atual é exclusivo do Dono; não existe login de cliente nem dados reais de empresas. `docs/MODELO_DE_DADOS.md` é um modelo conceitual, não prova de tabelas já criadas.
- O protótipo em `ui/saas.py` usa dados fictícios em `st.session_state`, após a identidade do Dono ser revalidada. Não usa cliente Supabase para escrita. A prévia do cliente é uma tela dentro do painel do Dono, não um portal autenticado.

## Requisitos e regras comerciais

| Regra | Definição |
|---|---|
| Planos | Mensal = 1 mês, semestral = 6 meses, anual = 12 meses; preço armazenado em `planos.valor`, editável pelo Dono após implantação segura. |
| Vencimento | Instante UTC exclusivo: há acesso em `agora < vencimento_em`. Apresentar no fuso `America/Sao_Paulo`. |
| Dia-base | Dia da contratação preservado; se não existir no mês alvo, usar último dia desse mês, sem deslocar o dia-base posterior. |
| Renovação antecipada | Acrescenta o período ao vencimento atual, preservando dias já pagos. |
| Renovação vencida | Começa na confirmação; redefine o dia-base. |
| Teste gratuito | 24 horas corridas; concessões ficam em `periodos_teste`. Não altera vencimento pago. Se houver período pago válido, ele prevalece; o teste pode cobrir o intervalo após o vencimento. Concessão repetida não encurta teste ativo. |
| Bloqueio | `empresas.bloqueada` prevalece sobre pagamento e teste. Desbloquear não modifica vencimento. |
| Cancelamento | Revoga acesso contratado. Retomada exige fluxo explícito de nova contratação. |
| Plano | Alteração comercial exige confirmação e auditoria; sem cobrança proporcional automática. |
| Valores | Só mostrar recebido/pendente como valores reais após reconciliação com provedor. Comprovante do cliente não confirma pagamento. |

Estado apresentado é derivado de contrato, bloqueio, vencimento e teste; não deve ser salvo como uma única coluna mutável. `estado_financeiro`, `estado_contratual` e bloqueio são independentes. Toda ação administrativa exige justificativa, ator autenticado, data e empresa. O protótipo demonstra o fluxo, mas sua auditoria em memória não é permanente.

## Telas

**Dono:** indicadores → empresas com pesquisa, filtro e ordenação → detalhe e ações com justificativa → cadastro → planos → pagamentos → auditoria. Os indicadores monetários reais mostram “Sem dados reais”.

**Cliente futuro:** Minha assinatura (plano, valor, vencimento, situação) → regularização (cobrança verificada) → central de notificações (histórico e marcar lida). Assinatura vencida permite essas telas, mas bloqueia WhatsApp, regras e campanhas no gateway/API e nas políticas de dados operacionais. A página atual de WhatsApp não é uma API operacional e permanece demonstrativa.

## Modelo e permissões

`database/004_saas_PROPOSTA.sql` propõe `empresas` 1:N `usuarios_empresas`, `empresas` 1:1 `assinaturas`, `planos` 1:N `assinaturas`, e 1:N para `periodos_teste`, `cobrancas`, `pagamentos`, `notificacoes` e `auditoria_administrativa`. `auth.users.id` é UUID e vincula usuários sem guardar senhas. Cobrança, assinatura e pagamento permanecem entidades separadas. `eventos_pagamento` identifica eventos de webhook para idempotência.

| Recurso | Dono | Administrador da empresa | Equipe |
|---|---|---|---|
| Empresas e vínculos | Gerenciar via RPC auditada | Ler a própria | Ler a própria |
| Plano, assinatura, cobrança, pagamento | Gerenciar via RPC auditada | Ler os próprios | Ler os próprios conforme produto |
| Vencimento, status financeiro, bloqueio | Alterar via RPC auditada | Sem escrita | Sem escrita |
| Notificações | Consultar conforme suporte | Ler próprias e marcar lida | Ler destinadas ao usuário e marcar lida |
| Dados operacionais | Conforme necessidade explícita | Própria empresa com assinatura válida | Própria empresa e papel autorizado |

RLS é obrigatória em todas as tabelas. A proposta concede leitura por vínculo da empresa, registra leitura de notificações por usuário em `notificacoes_lidas` e reserva escrita comercial a fluxos com `sou_dono()`, validação, transação e auditoria. A proposta local 005 já prepara cadastro com RPCs `SECURITY INVOKER`, RLS de Dono e triggers privados auditados; continua pendente de homologação, sem ativação nesta etapa. A 004 revoga também privilégios de `PUBLIC`, para impedir herança de grants permissivos antes de conceder os acessos mínimos. Antes de aplicar, revisar a implementação de `sou_dono()`, os grants e o esquema remoto. A função de vínculo fica no esquema `saas_private` e deve ser testada contra recursão e bypass de RLS. O portal de clientes exige uma nova rota de autenticação separada; **não** relaxar a validação de Dono no gateway existente. Quando APIs operacionais forem introduzidas, resolver `empresa_id` pelo usuário autenticado, aplicar RLS e checar o direito de acesso no servidor em toda operação. Nunca aceitar papel, preço, status ou empresa enviados pelo navegador como autoridade.

## Pagamentos e notificações

Adaptador futuro: criar intenção de cobrança com chave idempotente → armazenar referência externa → exibir Pix quando suportado → receber webhook autenticado → consultar o pagamento na API do Mercado Pago → em transação, deduplicar evento e pagamento, registrar confirmação, renovar a assinatura e emitir evento de notificação. Rejeição, cancelamento e estorno atualizam o financeiro, com regra de revogação a definir. Credencial e segredo de webhook ficam somente no servidor. Confirmar na documentação vigente do provedor quais produtos suportam assinatura recorrente e Pix; não supor que ambos usam o mesmo fluxo.

Um trabalhador agendado no servidor consulta vencimentos em UTC, independente de navegador, e cria notificações com chave única `(empresa_id, chave_evento)`: `vence_10`, `vence_5`, `vencida`, `pagamento_confirmado`, `renovada`, `bloqueada`, `teste_concedido`, `teste_encerrado`. A chave inclui o ID do período ou cobrança para permitir ciclos futuros sem duplicar o mesmo evento. Registrar criação, envio futuro e leitura separadamente. Modelos aceitam apenas variáveis de uma lista permitida: nome, empresa, plano, valor, vencimento, dias restantes e link de cobrança; QR Pix somente se gerado pelo provedor. E-mail permanece desativado até escolha de serviço, remetente e conteúdo. Avisos de teste não geram cobrança.

## Fases e homologação

1. **Concluído localmente:** análise, regras puras, protótipo navegável do Dono, prévia do cliente, migração proposta e testes unitários. A memória do protótipo é efêmera e não representa persistência comercial.
2. **Revisão necessária:** confirmar esquema Supabase existente, SQL de `sou_dono()`, políticas RLS, fluxo de convite Auth, preços, cancelamento/estorno, mudança de plano e política de múltiplos testes.
3. **Após aprovação de migração remota:** reconciliar as propostas 004/005 com o catálogo, homologar as RPCs de cadastro já preparadas e implementar somente as ações comerciais ainda ausentes, testar com dois usuários de empresas diferentes e Dono, inclusive acesso direto a tabelas, consultas cruzadas, revogação e vencimento. Separar autenticação de cliente sem mudar o gateway do Dono.
4. **Depois:** integrar adaptador sandbox de pagamento, webhook verificado, trabalhador de notificações e portal real. Testar duplicidade, pagamento pendente, falha de API, fuso horário e concorrência. Ativar cobrança, e-mail e publicação somente com aprovação própria.

Comandos locais: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Para revisar as telas, executar `iniciar.py` conforme README e entrar como Dono no ambiente já configurado; abrir “Assinaturas SaaS”. Nunca usar dados reais na prévia.
