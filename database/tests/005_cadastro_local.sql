-- SOMENTE banco PostgreSQL local descartável; nunca executar no Supabase remoto.
-- psql -X -v ON_ERROR_STOP=1 -d botwhats_saas_test -f database/tests/005_cadastro_local.sql
\set ON_ERROR_STOP on
\ir 004_rls_local.sql
\ir ../005_saas_cadastro_PROPOSTA.sql

set role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',false);

-- RPC cria empresa e assinatura na mesma transação e dois eventos de auditoria.
do $$
declare
  primeira uuid;
  repetida uuid;
begin
  primeira := public.saas_cadastrar_empresa(
    'Empresa C','Responsável C','Cadastro homologação',
    '30000000-0000-0000-0000-000000000001');
  repetida := public.saas_cadastrar_empresa(
    'Empresa C','Responsável C','Cadastro homologação',
    '30000000-0000-0000-0000-000000000001');
  if primeira <> repetida then
    raise exception 'Cadastro repetido retornou outra empresa';
  end if;
  begin
    perform public.saas_cadastrar_empresa(
      'Empresa diferente','Responsável C','Cadastro homologação',
      '30000000-0000-0000-0000-000000000001');
    raise exception 'Chave reutilizada com dados diferentes foi aceita';
  exception when unique_violation then
    null;
  end;
end $$;
select public.saas_criar_plano('Semestral',6,450.00,'Novo plano homologação');
do $$ begin
  if (select count(*) from public.empresas) <> 3
     or (select count(*) from public.assinaturas) <> 3
     or (select count(*) from public.planos) <> 2
     or (select count(*) from public.auditoria_administrativa) <> 3 then
    raise exception 'Cadastro atômico ou auditoria falhou';
  end if;
end $$;

-- Nem mesmo o Dono deve conseguir pular a justificativa/auditoria via INSERT direto.
do $$ begin
  begin
    perform pg_catalog.set_config('saas.justificativa', '', true);
    insert into public.empresas(nome,responsavel) values ('Sem auditoria','Pessoa');
    raise exception 'INSERT direto sem justificativa foi permitido';
  exception when sqlstate '22023' then
    null;
  end;
end $$;

-- Força falha na assinatura para provar rollback da empresa e da auditoria.
reset role;
create function saas_private.falhar_assinatura_teste() returns trigger
language plpgsql set search_path = '' as $$ begin
  raise exception 'Falha simulada local' using errcode = '23514';
end $$;
create trigger falhar_assinatura_teste before insert on public.assinaturas
  for each row execute function saas_private.falhar_assinatura_teste();
set role authenticated;
do $$ declare antes bigint; begin
  select count(*) into antes from public.auditoria_administrativa;
  begin
    perform public.saas_cadastrar_empresa('Rollback local','Pessoa','Teste de atomicidade',
      '30000000-0000-0000-0000-000000000009');
    raise exception 'Falha da assinatura não foi propagada';
  exception when check_violation then null;
  end;
  if exists (select 1 from public.empresas where nome = 'Rollback local')
     or (select count(*) from public.auditoria_administrativa) <> antes then
    raise exception 'Rollback deixou empresa ou auditoria parcial';
  end if;
end $$;
reset role;
drop trigger falhar_assinatura_teste on public.assinaturas;
drop function saas_private.falhar_assinatura_teste();

-- Mesmo bloqueada/vencida, a empresa deve poder consultar a assinatura para
-- regularização. Isso NÃO concede acesso operacional (ainda não implementado).
update public.empresas set bloqueada = true
  where id = '10000000-0000-0000-0000-000000000001';
update public.assinaturas set inicio_em = now() - interval '2 months',
  vencimento_em = now() - interval '1 day', estado_contratual = 'vigente'
  where empresa_id = '10000000-0000-0000-0000-000000000001';
set role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',false);

-- Cliente não pode alterar bloqueio, preço, vencimento nem cadastrar plano/contrato.
do $$ declare comando text; begin
  foreach comando in array array[
    'update public.empresas set bloqueada = false',
    'update public.planos set valor = 0',
    'update public.assinaturas set vencimento_em = now() + interval ''1 year''',
    'insert into public.planos(nome,meses,valor) values (''Fraude'',1,0)',
    'insert into public.assinaturas(empresa_id) values (''10000000-0000-0000-0000-000000000001'')',
    'select public.saas_criar_plano(''Fraude RPC'',1,0,''Não autorizado'')'
  ] loop
    begin
      execute comando;
      raise exception 'Alteração comercial indevida permitida';
    exception when insufficient_privilege then null;
    end;
  end loop;
  if not (select bloqueada from public.empresas)
     or not (select vencimento_em < now() from public.assinaturas) then
    raise exception 'Estado bloqueado/vencido foi alterado';
  end if;
  if exists (select 1 from public.empresas
      where id = '10000000-0000-0000-0000-000000000002') then
    raise exception 'Cliente acessou outra empresa';
  end if;
end $$;
do $$ begin
  begin
    perform public.saas_cadastrar_empresa(
      'Fraude','Pessoa','Não autorizado',
      '30000000-0000-0000-0000-000000000002');
    raise exception 'Cliente criou empresa';
  exception when insufficient_privilege then
    null;
  end;
  if (select count(*) from public.empresas) <> 1
     or (select count(*) from public.assinaturas) <> 1
     or (select count(*) from public.auditoria_administrativa) <> 0 then
    raise exception 'RLS de cliente falhou após tentativa de escrita';
  end if;
end $$;
reset role;
\echo CADASTRO_LOCAL_OK
