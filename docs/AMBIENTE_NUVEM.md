# BotWhats — ambiente de desenvolvimento na nuvem

Status: **preparacao**; ainda nao foi executado nem homologado em um GitHub Codespace.

## Antes de criar um Codespace

- O fork atual `smaineikerRobert/painel-botwhats` e **publico**. Para o SaaS comercial, criar um **repositorio privado independente** e importar a branch `desenvolvimento-saas` (revisar o historico Git para segredos antes de importar).
- Confirmar que todos os commits locais foram enviados ao repositorio, pois `git status` limpo nao comprova a sincronizacao remota.
- Nao enviar `.env`, chaves de `service_role`, tokens de sessao ou dumps de banco ao GitHub.
- O Codespaces e um ambiente de **desenvolvimento** que pode parar e ser recriado; nao e hospedagem permanente.

## Preparar segredos (somente no repositorio privado)

Em GitHub > Settings > Secrets and variables > Codespaces, cadastrar:

- `SUPABASE_URL` — URL do projeto Supabase autorizado.
- `SUPABASE_PUBLISHABLE_KEY` — chave publicavel do projeto.

Nunca imprimir os valores em terminal, logs, issues ou mensagens. O backend le essas variaveis de ambiente; no Windows continua aceitando `.env`.

## Criar e executar

1. No **repositorio privado**, selecione a branch `desenvolvimento-saas` e `Code > Codespaces > Create codespace`.
2. Aguarde a criacao do ambiente e a instalacao dos requisitos via `.devcontainer/devcontainer.json`.
3. No terminal do Codespace, na raiz do projeto, execute:
   ```bash
   bash scripts/iniciar_codespaces.sh
   ```
4. Na aba **PORTS**, confira que a porta `8501` esta com visibilidade **Private** e nunca `Public`.
5. Abra a URL HTTPS encaminhada pelo Codespaces. A origem prevista tem o formato
   `https://<codespace>-8501.<dominio-de-portas>` e e obtida pelas variaveis fornecidas pelo GitHub.
6. Homologue: login Dono, F5, logout, janela anonima, CSRF e WebSocket; nao presuma compatibilidade do gateway com proxy sem esses testes.
7. Interrompa o Codespace quando nao estiver usando para controlar custos.

## Limites importantes

O gateway atual usa `--behind-tls-proxy`: o TLS termina no encaminhamento HTTPS do GitHub e a aplicacao recebe HTTP internamente. **O encaminhamento de Host, Origin, cookies e WebSocket precisa ser validado no ambiente real.** Se houver HTTP 403 ou erro no WebSocket, nao aceite `Origin: null` ou remova CSRF; diagnostique o proxy/headers.

As sessoes de login ficam na memoria do processo Python e sao perdidas ao reiniciar o Codespace; isso nao afeta os dados persistidos no Supabase. A migracao SQL SaaS 004/005 **nao esta aplicada** ao banco remoto. Nao habilitar clientes reais, cobrancas ou webhook nesta etapa.

A importacao para repositorio privado e a criacao de Codespace nao sao realizadas automaticamente por estes arquivos.
