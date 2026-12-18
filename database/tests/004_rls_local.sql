-- Executar SOMENTE em banco PostgreSQL local descartável, com psql e papel administrador:
-- psql -X -v ON_ERROR_STOP=1 -d botwhats_saas_test -f database/tests/004_rls_local.sql
-- Este arquivo cria papéis e objetos de teste; NUNCA executar no Supabase remoto.
\set ON_ERROR_STOP on
create role authenticated nologin;
create role anon nologin;
create schema auth;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;
create function public.sou_dono() returns boolean language sql stable as $$
  select (select auth.uid()) = '00000000-0000-0000-0000-000000000001'::uuid
$$;
grant usage on schema public, auth to authenticated;
grant execute on function auth.uid(), public.sou_dono() to authenticated;
insert into auth.users(id) values
 ('00000000-0000-0000-0000-000000000001'),
 ('00000000-0000-0000-0000-000000000002'),
 ('00000000-0000-0000-0000-000000000003'),
 ('00000000-0000-0000-0000-000000000004');

-- Simula defaults permissivos herdados via PUBLIC: a proposta deve removê-los.
alter default privileges in schema public grant all on tables to public;
\ir ../004_saas_PROPOSTA.sql
alter default privileges in schema public revoke all on tables from public;

insert into public.empresas(id,nome,responsavel) values
 ('10000000-0000-0000-0000-000000000001','Empresa A','Pessoa A'),
 ('10000000-0000-0000-0000-000000000002','Empresa B','Pessoa B');
insert into public.usuarios_empresas(empresa_id,usuario_id,papel) values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002','administrador'),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000003','administrador');
insert into public.planos(id,nome,meses,valor) values
 ('20000000-0000-0000-0000-000000000001','Mensal',1,100);
insert into public.assinaturas(id,empresa_id,plano_id,inicio_em,vencimento_em) values
 ('30000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001',now(),now()+interval '30 days'),
 ('30000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000001',now(),now()+interval '30 days');
insert into public.cobrancas(id,empresa_id,assinatura_id,valor,status) values
 ('40000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','30000000-0000-0000-0000-000000000001',100,'pendente'),
 ('40000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000002','30000000-0000-0000-0000-000000000002',100,'pendente');
insert into public.pagamentos(empresa_id,cobranca_id,id_externo,valor,confirmado_em) values
 ('10000000-0000-0000-0000-000000000001','40000000-0000-0000-0000-000000000001','pag-a',100,now()),
 ('10000000-0000-0000-0000-000000000002','40000000-0000-0000-0000-000000000002','pag-b',100,now());
insert into public.notificacoes(id,empresa_id,chave_evento,titulo,corpo) values
 ('50000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','evento-a','A','A'),
 ('50000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000002','evento-b','B','B');

-- Atributos comerciais devem estar indisponíveis para escrita direta de clientes.
do $$ begin
  if has_table_privilege('authenticated','public.assinaturas','UPDATE')
    or has_table_privilege('authenticated','public.assinaturas','INSERT')
    or has_table_privilege('authenticated','public.planos','UPDATE')
    or has_table_privilege('authenticated','public.usuarios_empresas','UPDATE')
    or has_table_privilege('authenticated','public.pagamentos','INSERT')
    or has_table_privilege('authenticated','public.notificacoes','UPDATE')
    or has_table_privilege('anon','public.empresas','SELECT')
    or has_table_privilege('anon','public.pagamentos','SELECT') then
    raise exception 'Grant comercial indevido';
  end if;
end $$;

set role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',false);
do $$ begin
  if (select count(*) from public.empresas) <> 1
    or (select count(*) from public.usuarios_empresas) <> 1
    or (select count(*) from public.assinaturas) <> 1
    or (select count(*) from public.cobrancas) <> 1
    or (select count(*) from public.pagamentos) <> 1
    or (select count(*) from public.notificacoes) <> 1 then
    raise exception 'Isolamento da empresa A falhou';
  end if;
end $$;
insert into public.notificacoes_lidas(notificacao_id,usuario_id)
values ('50000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002');
do $$ begin
  if (select count(*) from public.notificacoes_lidas) <> 1 then
    raise exception 'Leitura de notificação própria falhou';
  end if;
end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',false);
do $$ begin
  if (select count(*) from public.empresas) <> 1
    or (select nome from public.empresas limit 1) <> 'Empresa B'
    or (select count(*) from public.cobrancas) <> 1
    or (select count(*) from public.pagamentos) <> 1
    or (select count(*) from public.notificacoes_lidas) <> 0 then
    raise exception 'Isolamento da empresa B falhou';
  end if;
end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000004',false);
do $$ begin
  if (select count(*) from public.empresas) <> 0
    or (select count(*) from public.assinaturas) <> 0
    or (select count(*) from public.pagamentos) <> 0 then
    raise exception 'Usuário sem vínculo obteve dados';
  end if;
end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',false);
do $$ begin
  if (select count(*) from public.empresas) <> 2
    or (select count(*) from public.assinaturas) <> 2 then
    raise exception 'Dono não consegue ler empresas';
  end if;
end $$;
reset role;
\echo RLS_LOCAL_OK
