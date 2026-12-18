-- PROPOSTA LOCAL, NÃO APLICADA. Revisar no projeto Supabase antes de executar.
-- Depende da RPC public.sou_dono() já existente, que deve ser segura e baseada em auth.uid().
-- PRÉ-CONDIÇÃO: inventariar pg_catalog, grants, políticas e extensões no destino;
-- CREATE TABLE sem IF NOT EXISTS falha fechado se já houver objeto com o mesmo nome.
begin;

create schema saas_private;
revoke all on schema saas_private from public, anon, authenticated;
grant usage on schema saas_private to authenticated;

create table public.empresas (
  id uuid primary key default gen_random_uuid(), nome text not null check (length(btrim(nome)) between 1 and 120),
  responsavel text not null check (length(btrim(responsavel)) between 1 and 120),
  bloqueada boolean not null default false, criada_em timestamptz not null default now());
create table public.usuarios_empresas (
  empresa_id uuid not null references public.empresas(id), usuario_id uuid not null references auth.users(id),
  papel text not null check (papel in ('administrador','equipe')), ativo boolean not null default true,
  primary key (empresa_id, usuario_id));
create table public.planos (
  id uuid primary key default gen_random_uuid(), nome text not null unique,
  meses integer not null check (meses in (1,6,12)), valor numeric(12,2) not null check (valor >= 0),
  ativo boolean not null default true);
create table public.assinaturas (
  id uuid primary key default gen_random_uuid(), empresa_id uuid not null unique references public.empresas(id),
  plano_id uuid references public.planos(id), inicio_em timestamptz not null default now(),
  vencimento_em timestamptz, dia_base smallint check (dia_base between 1 and 31),
  estado_contratual text not null default 'aguardando' check (estado_contratual in ('aguardando','vigente','cancelada')),
  estado_financeiro text not null default 'sem_cobranca' check (estado_financeiro in ('sem_cobranca','pendente','confirmado','recusado','estornado')),
  check (vencimento_em is null or vencimento_em > inicio_em), unique (id, empresa_id));
create table public.periodos_teste (
  id uuid primary key default gen_random_uuid(), empresa_id uuid not null references public.empresas(id),
  inicio_em timestamptz not null, fim_em timestamptz not null,
  concedido_por uuid not null references auth.users(id), check (fim_em = inicio_em + interval '24 hours'));
create table public.cobrancas (
  id uuid primary key default gen_random_uuid(), empresa_id uuid not null references public.empresas(id),
  assinatura_id uuid not null references public.assinaturas(id), referencia_externa text unique,
  valor numeric(12,2) not null check (valor >= 0), status text not null check (status in ('pendente','confirmada','recusada','cancelada','estornada')),
  criada_em timestamptz not null default now(), vence_em timestamptz,
  unique (id, empresa_id), foreign key (assinatura_id, empresa_id) references public.assinaturas(id, empresa_id));
create table public.pagamentos (
  id uuid primary key default gen_random_uuid(), empresa_id uuid not null references public.empresas(id),
  cobranca_id uuid not null references public.cobrancas(id), id_externo text not null unique,
  valor numeric(12,2) not null check (valor >= 0), confirmado_em timestamptz not null,
  foreign key (cobranca_id, empresa_id) references public.cobrancas(id, empresa_id));
create table public.modelos_notificacao (
  id uuid primary key default gen_random_uuid(), codigo text not null unique, titulo text not null, corpo text not null, ativo boolean not null default true);
create table public.notificacoes (
  id uuid primary key default gen_random_uuid(), empresa_id uuid not null references public.empresas(id),
  usuario_id uuid references auth.users(id), modelo_id uuid references public.modelos_notificacao(id),
  chave_evento text not null, titulo text not null, corpo text not null,
  criada_em timestamptz not null default now(),
  unique (empresa_id, chave_evento));
create table public.notificacoes_lidas (
  notificacao_id uuid not null references public.notificacoes(id),
  usuario_id uuid not null references auth.users(id),
  lida_em timestamptz not null default now(),
  primary key (notificacao_id, usuario_id));
create table public.auditoria_administrativa (
  id uuid primary key default gen_random_uuid(), empresa_id uuid references public.empresas(id),
  ator_id uuid not null references auth.users(id), acao text not null, justificativa text not null,
  criada_em timestamptz not null default now());
create table public.eventos_pagamento (
  id uuid primary key default gen_random_uuid(), provedor text not null,
  evento_externo text not null, recebido_em timestamptz not null default now(),
  processado_em timestamptz, unique (provedor, evento_externo));

create index usuarios_empresas_usuario_idx on public.usuarios_empresas(usuario_id) where ativo;
create index notificacoes_empresa_criada_idx on public.notificacoes(empresa_id, criada_em desc);
create index assinaturas_vencimento_idx on public.assinaturas(vencimento_em);

-- A função é usada somente para leitura de escopo. Conferir implementação remota
-- antes de aplicar: uma RPC sou_dono vulnerável comprometeria todas estas políticas.
create function saas_private.empresa_vinculada(alvo uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.usuarios_empresas ue
    where ue.empresa_id = alvo and ue.usuario_id = (select auth.uid()) and ue.ativo)
$$;
revoke all on function saas_private.empresa_vinculada(uuid) from public, anon;
grant execute on function saas_private.empresa_vinculada(uuid) to authenticated;

-- Clientes só leem os próprios registros. Nenhuma escrita cliente em termos comerciais.
do $$ declare tabela text; begin
  foreach tabela in array array['empresas','usuarios_empresas','planos','assinaturas','periodos_teste','cobrancas','pagamentos','modelos_notificacao','notificacoes','notificacoes_lidas','auditoria_administrativa','eventos_pagamento'] loop
    execute format('alter table public.%I enable row level security', tabela);
    -- PUBLIC também precisa ser revogado: seus grants são herdados por todos os papéis.
    execute format('revoke all on public.%I from public, anon, authenticated', tabela);
  end loop;
end $$;
grant select on public.empresas, public.usuarios_empresas, public.planos, public.assinaturas,
  public.periodos_teste, public.cobrancas, public.pagamentos, public.notificacoes to authenticated;
grant select on public.notificacoes_lidas to authenticated;
grant insert (notificacao_id, usuario_id) on public.notificacoes_lidas to authenticated;
create policy empresas_ler on public.empresas for select to authenticated
  using ((select public.sou_dono()) or saas_private.empresa_vinculada(id));
create policy usuarios_ler on public.usuarios_empresas for select to authenticated
  using ((select public.sou_dono()) or saas_private.empresa_vinculada(empresa_id));
create policy planos_ler on public.planos for select to authenticated using (true);
create policy assinaturas_ler on public.assinaturas for select to authenticated
  using ((select public.sou_dono()) or saas_private.empresa_vinculada(empresa_id));
create policy testes_ler on public.periodos_teste for select to authenticated
  using ((select public.sou_dono()) or saas_private.empresa_vinculada(empresa_id));
create policy cobrancas_ler on public.cobrancas for select to authenticated
  using ((select public.sou_dono()) or saas_private.empresa_vinculada(empresa_id));
create policy pagamentos_ler on public.pagamentos for select to authenticated
  using ((select public.sou_dono()) or saas_private.empresa_vinculada(empresa_id));
create policy notificacoes_ler on public.notificacoes for select to authenticated
  using ((select public.sou_dono()) or (saas_private.empresa_vinculada(empresa_id) and (usuario_id is null or usuario_id = (select auth.uid()))));
create policy notificacoes_lidas_ler on public.notificacoes_lidas for select to authenticated
  using (usuario_id = (select auth.uid()));
create policy notificacoes_lidas_inserir on public.notificacoes_lidas for insert to authenticated
  with check (usuario_id = (select auth.uid()) and exists (
    select 1 from public.notificacoes n where n.id = notificacao_id));

-- Escritas administrativas posteriores devem exigir sou_dono(), auditoria e
-- transação única. A proposta 005 usa RPCs SECURITY INVOKER e RLS de Dono.
commit;
