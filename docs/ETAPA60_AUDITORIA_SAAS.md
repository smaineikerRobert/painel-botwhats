# Etapa 60 — auditoria e preparação da persistência SaaS

Data: 24/11/2026. Branch verificada pelo `.git/HEAD`: `desenvolvimento-saas`. Esta etapa não alterou o Supabase, não aplicou SQL remoto e não criou clientes ou cobranças reais.

## Achados e correções

| Achado | Impacto | Tratamento |
|---|---|---|
| `sou_dono()` é chamada em `backend/auth.py` na autenticação e em cada validação do gateway, mas seu SQL não consta do repositório. | Não é possível provar que a função confere o UID, tem `search_path` seguro ou grants corretos. | Bloqueador para migração remota; exigir definição e privilégios do catálogo. O login persistente e o gateway não foram alterados. |
| O documento `MODELO_DE_DADOS.md` é conceitual e não prova a existência das tabelas no banco. | `CREATE TABLE` pode colidir com objetos existentes. | A migração revisada falha fechado em colisão. Inventariar objetos, colunas, constraints, políticas e grants antes de aplicá-la. Não usar `IF NOT EXISTS` para encobrir divergências. |
| A função `public.saas_empresa_vinculada` proposta ficaria no esquema de API. | Acrescentaria uma RPC pública de consulta de vínculo. | Movida para `saas_private.empresa_vinculada`, com `search_path` vazio, `EXECUTE` restrito e uso apenas nas políticas. Confirmar que `saas_private` não está nos esquemas expostos pelo PostgREST. |
| `notificacoes.lida_em` era compartilhada por registro e podia ser modificada por qualquer destinatário de aviso da empresa. | Um usuário marcaria o aviso como lido para todos. | Substituída por `notificacoes_lidas` com chave `(notificacao_id, usuario_id)`, RLS por UID e inserção restrita a colunas de identificação. |
| `adicionar_meses(..., dia_base=0)` aceitava zero por usar `or`. | Dia-base inválido poderia ser silenciosamente substituído. | Corrigido para validar zero; teste acrescentado. |
| A escrita comercial não tem RPCs implementadas. | Não há persistência real segura de cadastro, preço, vencimento ou pagamento. | Mantidos sem `INSERT/UPDATE/DELETE` para clientes. As RPCs transacionais, auditoria e validação da identidade são trabalho da próxima etapa. |
| A migração não tem políticas para tabelas operacionais (conversas, campanhas etc.). | Vencimento ainda não bloqueia operações reais na camada de dados. | Implementar somente depois de confirmar o esquema operacional; não anunciar controle de acesso SaaS pronto. |

## Revisão de autenticação e esquema remoto

O gateway confere origem e cookie opaco, guarda tokens em memória, revalida `get_user` e requer que `sou_dono()` retorne **booleano `true`**. Falhas revogam a sessão. `ui/saas.py` só é alcançada depois de `proteger_painel()` e revalida a identidade. A prévia usa somente `st.session_state` e dados fictícios. Nenhuma permissão de cliente foi adicionada ao gateway do Dono.

Foi tentado um inventário somente leitura do OpenAPI PostgREST por `scripts/inspecionar_schema_saas.py`. Dentro do sandbox houve falha de rede; fora dele o servidor respondeu **HTTP 401**. A chave publicável do `.env` não forneceu inventário autorizado. Não há credenciais de banco, servidor PostgreSQL local, `psql`, Docker ou WSL disponíveis nesta estação. Portanto **não foi possível verificar a definição real de `sou_dono()` nem descartar colisões no Supabase**. Nenhum valor de `.env`, token, cookie ou URL foi impresso.

O inventário autorizado deverá confirmar ao menos: `public.empresas`, `usuarios_empresas`, `planos`, `assinaturas`, `periodos_teste`, `cobrancas`, `pagamentos`, `notificacoes`, `notificacoes_lidas`, `modelos_notificacao`, `auditoria_administrativa`, `eventos_pagamento`, esquema `saas_private`, função `public.sou_dono()`, grants e todas as políticas RLS. A migração `003_perfil_usuario_PROPOSTA.sql` também é apenas proposta; conferir se foi aplicada antes de assumir qualquer dependência futura.

Consultas **somente leitura** para uma sessão SQL administrativa autorizada no ambiente de homologação:

```sql
select n.nspname, c.relname, c.relkind, c.relrowsecurity, c.relforcerowsecurity
from pg_catalog.pg_class c join pg_catalog.pg_namespace n on n.oid = c.relnamespace
where n.nspname in ('public','saas_private') order by 1,2;
select n.nspname, p.proname, pg_catalog.pg_get_functiondef(p.oid) as definicao,
       p.prosecdef, p.proconfig, p.proacl
from pg_catalog.pg_proc p join pg_catalog.pg_namespace n on n.oid = p.pronamespace
where (n.nspname = 'public' and p.proname = 'sou_dono')
   or (n.nspname = 'saas_private');
select schemaname, tablename, policyname, cmd, roles, qual, with_check
from pg_catalog.pg_policies where schemaname in ('public','saas_private') order by 1,2,3;
select table_schema, table_name, grantee, privilege_type
from information_schema.role_table_grants
where table_schema = 'public' order by 1,2,3,4;
```

Examinar os resultados em local seguro, sem colá-los em logs ou tickets se contiverem dados internos. Revisar também colunas, tipos, chaves e índices de tabelas com nomes coincidentes. `sou_dono()` deve usar identidade do JWT validado, não parâmetro de cliente ou e-mail manipulável, e ter `search_path` fixo se for `SECURITY DEFINER`.

## Políticas RLS e testes locais

`database/004_saas_PROPOSTA.sql` habilita RLS em todas as tabelas propostas, concede leitura de empresa apenas ao vínculo ativo ou Dono, limita a leitura financeira à empresa, não concede escrita comercial direta e limita marcação de leitura ao próprio UID e à notificação visível. O vínculo em `saas_private` usa uma consulta por `auth.uid()`; o dono da função deve ser o papel da migração capaz de ler `usuarios_empresas` sem recursão. Conferir proprietário, `BYPASSRLS` e esquemas expostos na homologação. O dono de tabela pode contornar RLS, por isso RPCs futuras devem ter validação explícita de Dono e testes com `authenticated` real.

O teste SQL executável para **PostgreSQL local descartável** está em `database/tests/004_rls_local.sql`. Ele cria duas empresas, dois clientes, um usuário sem vínculo e um Dono simulados; verifica leitura separada de empresas, vínculos, assinaturas, cobranças, pagamentos e notificações, ausência de grants de escrita comercial e leitura individual de notificações. **Não foi executado nesta estação** por falta de PostgreSQL. Os três testes em `tests/test_saas_sql.py` são inspeção estrutural e não substituem um teste de RLS no banco. Antes da implantação, executar o arquivo SQL em banco local limpo e complementar com tentativas explícitas de `UPDATE`/`INSERT` negadas usando clientes autenticados.

Os testes Python cobrem mensal, semestral e anual; fevereiro de 28/29 dias, mês de 30/31 dias, preservação do dia-base, renovação antecipada e vencida, instante exclusivo, teste de 24 horas, repetição, bloqueio e desbloqueio. O bloqueio administrativo prevalece e o desbloqueio preserva o vencimento.

## Diagnóstico do Chrome e suíte

O teste `test_browser_login` falhou repetidamente **dentro do sandbox** com WebSocket CDP encerrado (`WinError 10054`), às vezes seguido de arquivo Crashpad temporário em uso. O mesmo teste passou fora do sandbox sem mudança de código. Em seguida a suíte completa, também fora do sandbox, passou: **174 testes, 0 falhas, 0 erros**. Isso sustenta um problema de infraestrutura do Chrome headless no sandbox; não há evidência de regressão funcional no formulário. Avisos de depreciação do Starlette e de contexto do Streamlit não falharam testes.

Comandos usados:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_browser_login.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

## Procedimento para a próxima etapa

1. Obter acesso **somente leitura** ao catálogo de homologação e registrar inventário de objetos, SQL de `sou_dono()`, proprietários, grants, RLS, políticas e esquemas expostos. Resolver colisões por migração de dados revisada, nunca por sobrescrita implícita.
2. Instalar PostgreSQL local descartável, criar banco vazio e executar `psql -X -v ON_ERROR_STOP=1 -d botwhats_saas_test -f database/tests/004_rls_local.sql`. O teste cria papéis e objetos: não rodá-lo no Supabase. Corrigir qualquer falha e repetir com `anon`, Dono e dois usuários de empresas distintas.
3. Em homologação, revisar `004_saas_PROPOSTA.sql` contra o inventário e testar prévia de migração em cópia sem dados sensíveis. Confirmar integridade de FKs entre empresa, assinatura, cobrança e pagamento, idempotência e ausência de grants de escrita comercial.
4. Implementar RPCs de cadastro, convite/vínculo, plano, renovação, teste, bloqueio e cancelamento com `sou_dono()`, parâmetros validados, transação única e auditoria. Para leitura de cliente, criar rota separada da sessão do Dono e verificar assinatura no servidor e RLS dos recursos operacionais.
5. Implementar adaptador de pagamento apenas em sandbox, com consulta ao provedor antes da confirmação, webhook validado, deduplicação e transação. Implementar trabalhador de notificações independente do navegador e marcar leitura por usuário.
6. Executar testes de isolamento com tokens de teste distintos, revogação, vencimento e concorrência. Repetir a suíte completa, incluindo Chrome fora do sandbox, e fazer homologação visual dos três temas. Só então planejar aplicação remota, cobranças, e-mail e publicação mediante autorizações próprias.

**Estado:** preparado para revisão e teste de banco local; não homologado para persistência real nem produção.

## Revalidação econômica — 09/12/2026

Reutilizados cálculos, testes e diagnóstico do Chrome acima. A árvore já continha trabalho local da Etapa 61 (proposta 005, repositório, recuperação de senha e telas); ele foi preservado, sem ativação ou continuidade nesta revalidação. A observação anterior sobre ausência de RPCs refere-se à auditoria de 24/11: cadastro já foi preparado posteriormente, mas renovação, teste e bloqueio persistentes continuam pendentes.

Correção pontual: a 004 revogava grants de `anon` e `authenticated`, mas deixava eventuais privilégios herdados de `PUBLIC` intactos. Agora os três são revogados antes dos grants mínimos. Isso fecha a lacuna diante de defaults permissivos, sem afirmar que tal grant exista no remoto. O teste estrutural existente verifica a revogação e o roteiro SQL local simula esses defaults para testar o risco. A documentação foi alinhada às RPCs `SECURITY INVOKER` já presentes em 005.

Testes direcionados iniciais: **16 aprovados** (`test_saas*.py`), incluindo regras de calendário, renovação, teste de 24 h, bloqueio/desbloqueio e inspeção estrutural/RPC com mocks. Não foi necessário alterar `backend/saas.py`, autenticação, gateway ou interface. O diagnóstico histórico identifica o Chrome restrito/CDP como infraestrutura; não houve investigação por navegador repetida.

Resultado final desta revalidação: **188 testes aprovados em 23,355 s**, sem falhas, erros ou testes ignorados, em execução única da suíte completa fora do ambiente restrito, incluindo o Chrome nativo. Sintaxe Python e `git diff --check` conferidos; os avisos de contexto Streamlit/depreciação Starlette não causaram falhas. PostgreSQL/psql e Docker continuam indisponíveis; o roteiro SQL não foi executado e RLS real não é declarada homologada. Não houve acesso remoto, migração, cadastro real, cobrança, notificação, publicação, commit ou push.

A Etapa 61 pode prosseguir apenas em desenvolvimento local, sem ativar persistência remota: continuam necessárias revisão autorizada de catálogo/`sou_dono()`, compatibilidade de esquemas e execução dos testes RLS/triggers em PostgreSQL descartável. Não iniciar automaticamente essa etapa.
