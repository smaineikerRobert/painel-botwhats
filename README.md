# Painel BotWhats

Prévia local do módulo de assinaturas SaaS, regras comerciais, matriz de permissões,
migração SQL proposta e plano de homologação:
[docs/SAAS_ASSINATURAS.md](docs/SAAS_ASSINATURAS.md).

Primeira fatia de persistência de empresas e assinaturas pendentes, ainda sem
implantação remota: [docs/ETAPA61_PERSISTENCIA_SAAS.md](docs/ETAPA61_PERSISTENCIA_SAAS.md).

Auditoria da Etapa 60, diagnóstico do Chrome, limites da inspeção remota e roteiro de
homologação: [docs/ETAPA60_AUDITORIA_SAAS.md](docs/ETAPA60_AUDITORIA_SAAS.md).

Redesign, temas e estado da persistência de Meu Perfil:
[docs/REDESIGN_PERFIL.md](docs/REDESIGN_PERFIL.md).

Etapa 57 — prazos, renovação e homologação de sessões:
[docs/ETAPA57_SESSOES.md](docs/ETAPA57_SESSOES.md).

Diagnóstico e homologação do POST de login:
[docs/HOMOLOGACAO_LOGIN403.md](docs/HOMOLOGACAO_LOGIN403.md).

Painel Streamlit com login administrativo Supabase Auth. As quatro páginas são
Início (QR Code), Regras de Conversa, Disparo em Massa e Personalização. A conexão
WhatsApp, envio e salvamento de configurações continuam demonstrativos.

## Preparação no Windows

Na raiz do repositório:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure o `.env` local com `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY`, usando
o projeto e a RPC `sou_dono` já existentes. Não use `service_role` e não versione
credenciais. O modo padrão não cria usuários nem aplica mudanças remotas.

## Executar localmente

Para desenvolvimento exclusivamente em loopback, com exceção explícita de HTTP:

```powershell
.\.venv\Scripts\python.exe iniciar.py --origin http://127.0.0.1:8501 --allow-http-local
```

Abra `http://127.0.0.1:8501` no navegador. Acesse sempre o mesmo host configurado;
trocar `127.0.0.1` por `localhost` altera a origem. Nesse modo os cookies são
`HttpOnly` e `SameSite=Strict`, mas o transporte não tem TLS e o atributo `Secure`
é omitido. A exceção não é aceita para origens fora de loopback.

Para HTTPS local com certificado e chave já disponíveis:

```powershell
.\.venv\Scripts\python.exe iniciar.py --origin https://localhost:8501 --tls-cert caminho\cert.pem --tls-key caminho\key.pem
```

O certificado deve ser válido/confiável para o host usado. O cookie de login
será `__Host-botwhats_session`, `Secure`, `HttpOnly`, `SameSite=Strict`, sem Domain.
Se já existir um proxy TLS confiável, use `--origin https://seu-host` e
`--behind-tls-proxy`; o proxy precisa encaminhar Host, Origin, cookies e WebSocket.
Nenhum proxy ou publicação é configurado automaticamente. O servidor escuta
somente `127.0.0.1`, em um único processo.

Use **iniciar.py** como ponto de entrada. `streamlit run app.py` diretamente
bloqueia o painel, pois não inicializa as rotas que emitem cookies HttpOnly.

## Recuperação de senha

Na página de login, use **Esqueci minha senha**. Informe o e-mail da conta e abra
o link recebido; o painel permitirá definir uma nova senha. A solicitação não
revela se o e-mail está cadastrado. O código PKCE é trocado no servidor e a
recuperação não cria uma sessão de acesso ao painel. Após salvar, entre com a
nova senha.

Antes de usar esse fluxo com e-mails reais, adicione nas configurações de Auth
do projeto Supabase a URL de retorno da **mesma origem** usada por `iniciar.py`:
`<origem>/auth/recover/confirm?state=*`. Por exemplo, para o modo local acima:
`http://127.0.0.1:8501/auth/recover/confirm?state=*`. Verifique também se o
modelo de e-mail de recuperação respeita o `redirect_to` enviado pelo SDK e se
o envio de e-mails Auth está configurado. A configuração remota não é alterada
por este projeto.

O link só funciona enquanto o mesmo processo do gateway mantém o pedido PKCE
em memória (até 15 minutos). O código do Supabase expira antes disso; abra o
link logo após receber o e-mail. Reiniciar o servidor exige solicitar outro
link. O formulário de nova senha expira após 10 minutos e requer pelo menos
12 caracteres. Não há recuperação da senha original.

Se o formulário mostrar **Serviço de recuperação indisponível**, verifique a
conectividade e a URL do projeto no `.env` antes de tentar novamente. O comando
`.\.venv\Scripts\python.exe -m scripts.diagnosticar_auth` consulta somente a
disponibilidade pública do Auth e do DNS; não exibe endereço, chave ou dados de
contas. Uma confirmação genérica após o pedido não comprova a entrega do e-mail.

## Comportamento da sessão

O F5 restaura o login usando um identificador aleatório no cookie. Access token
e refresh token ficam apenas na memória do servidor, nunca na URL, em HTML,
localStorage ou sessionStorage. A identidade e a permissão Dono são consultadas
novamente antes de liberar o painel e em cada interação.

O limite é de oito horas por login e trinta minutos sem atividade. O SDK renova
os tokens quando necessário, com coordenação entre abas. Reiniciar o servidor
exige novo login. A página selecionada e rascunhos podem ser perdidos após F5.

**Sair** abre a confirmação de saída; o POST revoga o registro e remove o cookie,
mesmo se o Supabase estiver indisponível. Outras abas desse login perdem o acesso;
outros visitantes permanecem isolados. Nenhum token ou credencial é escrito em
logs. Não habilite logs de corpos/cookies em ferramentas externas.

Detalhes de arquitetura, HTTPS, CSRF, expiração e limitações:
[docs/SESSOES_PERSISTENTES.md](docs/SESSOES_PERSISTENTES.md).

O `app_backup.py` permanece como cópia histórica sem autenticação; o painel
atualizado é o `app.py`, servido por `iniciar.py`.

## Testes locais sem Supabase remoto

```powershell
$env:PYTHONPATH = (Get-Location).Path
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A suíte usa mocks, Streamlit AppTest e uma integração isolada com `st.App` real
e WebSocket. O script manual `tests/testar_login_dono.py` acessa o Supabase somente
se executado diretamente e não participa dos testes simulados.

Versões de validação: Python 3.15.2, Streamlit 1.67.0, Supabase 2.34.1,
Starlette 1.10.0 e Uvicorn 0.54.0. O Streamlit está fixado na versão validada por
causa da integração ASGI. Atualizações devem repetir a suíte completa.
