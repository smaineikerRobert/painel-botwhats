-- PROPOSTA LOCAL, NÃO EXECUTADA. Depende de 004_saas_PROPOSTA.sql e da
-- revisão da função public.sou_dono() e do esquema remoto.
-- Funções públicas são SECURITY INVOKER: a RLS continua aplicável ao JWT.
begin;

alter table public.empresas add column chave_cadastro uuid;
alter table public.empresas add constraint empresas_chave_cadastro_unica unique (chave_cadastro);

grant insert on public.empresas, public.assinaturas, public.planos to authenticated;
grant select on public.auditoria_administrativa to authenticated;

create policy empresas_dono_inserir on public.empresas for insert to authenticated
  with check ((select public.sou_dono()) is true);
create policy assinaturas_dono_inserir on public.assinaturas for insert to authenticated
  with check ((select public.sou_dono()) is true);
create policy planos_dono_inserir on public.planos for insert to authenticated
  with check ((select public.sou_dono()) is true);
create policy auditoria_dono_ler on public.auditoria_administrativa for select to authenticated
  using ((select public.sou_dono()) is true);

-- Toda inserção comercial, inclusive fora das RPCs, precisa de justificativa
-- e gera auditoria. O ator é obtido do JWT, nunca de um parâmetro do navegador.
create function saas_private.auditar_cadastro() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  justificativa text := nullif(pg_catalog.btrim(
    pg_catalog.current_setting('saas.justificativa', true)), '');
  empresa uuid;
  ator uuid := (select auth.uid());
begin
  if justificativa is null or pg_catalog.length(justificativa) > 200 or ator is null then
    raise exception 'Justificativa e identidade obrigatórias' using errcode = '22023';
  end if;
  if TG_TABLE_NAME = 'empresas' then
    empresa := new.id;
  elsif TG_TABLE_NAME = 'assinaturas' then
    empresa := new.empresa_id;
  else
    empresa := null;
  end if;
  insert into public.auditoria_administrativa(empresa_id, ator_id, acao, justificativa)
    values (empresa, ator, TG_TABLE_NAME || ':INSERT', justificativa);
  return new;
end;
$$;
revoke all on function saas_private.auditar_cadastro() from public, anon, authenticated;
create trigger saas_empresas_audit_insert after insert on public.empresas
  for each row execute function saas_private.auditar_cadastro();
create trigger saas_assinaturas_audit_insert after insert on public.assinaturas
  for each row execute function saas_private.auditar_cadastro();
create trigger saas_planos_audit_insert after insert on public.planos
  for each row execute function saas_private.auditar_cadastro();

create function public.saas_cadastrar_empresa(
  p_nome text, p_responsavel text, p_justificativa text, p_chave uuid) returns uuid
language plpgsql security invoker set search_path = '' as $$
declare novo_id uuid;
begin
  if (select public.sou_dono()) is not true then
    raise exception 'Acesso negado' using errcode = '42501';
  end if;
  if p_chave is null or p_nome is null or pg_catalog.length(pg_catalog.btrim(p_nome)) not between 1 and 120
     or p_nome ~ '[[:cntrl:]]'
     or p_responsavel is null or pg_catalog.length(pg_catalog.btrim(p_responsavel)) not between 1 and 120
     or p_responsavel ~ '[[:cntrl:]]'
     or p_justificativa is null or pg_catalog.length(pg_catalog.btrim(p_justificativa)) not between 1 and 200
     or p_justificativa ~ '[[:cntrl:]]' then
    raise exception 'Dados inválidos' using errcode = '22023';
  end if;
  perform pg_catalog.set_config('saas.justificativa', pg_catalog.btrim(p_justificativa), true);
  insert into public.empresas(nome, responsavel, chave_cadastro)
    values (pg_catalog.btrim(p_nome), pg_catalog.btrim(p_responsavel), p_chave)
    on conflict (chave_cadastro) do nothing returning id into novo_id;
  if novo_id is null then
    select id into novo_id from public.empresas
      where chave_cadastro = p_chave and nome = pg_catalog.btrim(p_nome)
        and responsavel = pg_catalog.btrim(p_responsavel);
    if novo_id is null then
      raise exception 'Chave de cadastro já utilizada' using errcode = '23505';
    end if;
  else
    insert into public.assinaturas(empresa_id) values (novo_id);
  end if;
  return novo_id;
end;
$$;
revoke all on function public.saas_cadastrar_empresa(text,text,text,uuid) from public, anon;
grant execute on function public.saas_cadastrar_empresa(text,text,text,uuid) to authenticated;

create function public.saas_criar_plano(
  p_nome text, p_meses integer, p_valor numeric, p_justificativa text) returns uuid
language plpgsql security invoker set search_path = '' as $$
declare novo_id uuid;
begin
  if (select public.sou_dono()) is not true then
    raise exception 'Acesso negado' using errcode = '42501';
  end if;
  if p_nome is null or pg_catalog.length(pg_catalog.btrim(p_nome)) not between 1 and 80
     or p_nome ~ '[[:cntrl:]]'
     or p_meses is null or p_meses not in (1, 6, 12) or p_valor is null or p_valor < 0
     or p_valor::text in ('NaN', 'Infinity', '-Infinity')
     or p_valor <> pg_catalog.round(p_valor, 2)
     or p_justificativa is null or pg_catalog.length(pg_catalog.btrim(p_justificativa)) not between 1 and 200
     or p_justificativa ~ '[[:cntrl:]]' then
    raise exception 'Dados inválidos' using errcode = '22023';
  end if;
  perform pg_catalog.set_config('saas.justificativa', pg_catalog.btrim(p_justificativa), true);
  insert into public.planos(nome, meses, valor)
    values (pg_catalog.btrim(p_nome), p_meses, p_valor) returning id into novo_id;
  return novo_id;
end;
$$;
revoke all on function public.saas_criar_plano(text,integer,numeric,text) from public, anon;
grant execute on function public.saas_criar_plano(text,integer,numeric,text) to authenticated;

commit;
