-- ETAPA 62: somente metadados; preparado, NÃO EXECUTADO remotamente.
-- Executar com o MESMO papel previsto para as migrações, em sessão autorizada.
-- Não repete a definição/grants de sou_dono(), administradores ou tabelas públicas.

-- 1. O esquema precisa estar ausente: CREATE SCHEMA da 004 não é idempotente.
select n.nspname as esquema_em_conflito,
       pg_catalog.pg_get_userbyid(n.nspowner) as proprietario
from pg_catalog.pg_namespace n where n.nspname = 'saas_private';

-- A lista de tabelas públicas já foi confirmada; ainda podem existir views,
-- sequências ou índices com nomes reservados pela 004 (mesmo namespace).
select c.relname as objeto_em_conflito, c.relkind
from pg_catalog.pg_class c
join pg_catalog.pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind not in ('r','p')
  and c.relname in (
    'empresas','usuarios_empresas','planos','assinaturas','periodos_teste',
    'cobrancas','pagamentos','modelos_notificacao','notificacoes',
    'notificacoes_lidas','auditoria_administrativa','eventos_pagamento',
    'usuarios_empresas_usuario_idx','notificacoes_empresa_criada_idx',
    'assinaturas_vencimento_idx')
order by c.relname;

-- Funções homônimas/sobrecargas podem colidir ou tornar a resolução RPC ambígua.
select n.nspname, p.proname,
       pg_catalog.pg_get_function_identity_arguments(p.oid) as argumentos,
       pg_catalog.pg_get_userbyid(p.proowner) as proprietario
from pg_catalog.pg_proc p
join pg_catalog.pg_namespace n on n.oid = p.pronamespace
where (n.nspname = 'public' and p.proname in ('saas_cadastrar_empresa','saas_criar_plano'))
   or (n.nspname = 'saas_private' and p.proname in ('empresa_vinculada','auditar_cadastro'))
order by 1,2,3;

-- 2. Pré-requisitos efetivos do papel de implantação, sem ler auth.users.
select current_user as papel_implantacao,
       current_setting('server_version') as versao,
       current_setting('search_path') as search_path,
       pg_catalog.has_database_privilege(current_user, current_database(), 'CREATE') as pode_criar_esquema,
       pg_catalog.has_schema_privilege(current_user, 'public', 'CREATE') as pode_criar_objetos,
       pg_catalog.has_schema_privilege(current_user, 'auth', 'USAGE') as pode_usar_auth,
       pg_catalog.has_column_privilege(current_user, 'auth.users', 'id', 'REFERENCES') as pode_referenciar_auth,
       pg_catalog.has_function_privilege(current_user, 'auth.uid()', 'EXECUTE') as pode_executar_uid;
select a.attname, pg_catalog.format_type(a.atttypid, a.atttypmod) as tipo
from pg_catalog.pg_attribute a
where a.attrelid = 'auth.users'::regclass and a.attname = 'id' and not a.attisdropped;

-- Somente identifica a função UUID que o search_path resolveria; NÃO a executa.
select n.nspname as esquema_uuid, p.proname,
       pg_catalog.format_type(p.prorettype, null) as retorno,
       pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE') as pode_executar
from pg_catalog.pg_proc p
join pg_catalog.pg_namespace n on n.oid = p.pronamespace
where p.oid = pg_catalog.to_regprocedure('gen_random_uuid()');

-- Clientes não podem herdar o papel proprietário das tabelas/funções novas.
select r.rolname, r.rolsuper, r.rolbypassrls,
       pg_catalog.pg_has_role(r.oid, current_user, 'MEMBER') as membro_do_papel_implantacao
from pg_catalog.pg_roles r where r.rolname in ('authenticated','anon');
select pg_catalog.pg_get_userbyid(d.defaclrole) as criador,
       coalesce(n.nspname, '*') as esquema, d.defaclobjtype, d.defaclacl
from pg_catalog.pg_default_acl d
left join pg_catalog.pg_namespace n on n.oid = d.defaclnamespace
where d.defaclrole = (select oid from pg_catalog.pg_roles where rolname = current_user)
  and (d.defaclnamespace = 0 or n.nspname in ('public','saas_private'));

-- 3. Somente configuração de esquemas PostgREST, sem segredos/JWT.
select current_setting('pgrst.db_schemas', true) as esquemas_sessao;
select coalesce(r.rolname, '*') as papel, coalesce(b.datname, '*') as banco,
       x.config as configuracao_esquemas
from pg_catalog.pg_db_role_setting s
left join pg_catalog.pg_roles r on r.oid = s.setrole
left join pg_catalog.pg_database b on b.oid = s.setdatabase
cross join lateral unnest(s.setconfig) as x(config)
where x.config like 'pgrst.db_schemas=%';
-- Resultado ausente NÃO prova que saas_private não esteja exposto.
-- Se a configuração vier do serviço, confirmar apenas a lista no painel autorizado.
