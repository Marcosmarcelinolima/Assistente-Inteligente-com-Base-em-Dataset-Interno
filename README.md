# Suporte E2 CRM

Aplicacao Flask + React para consultar casos de suporte no PostgreSQL, gerar uma resposta com IA e validar a mensagem antes de devolver ao usuario.

## Estrutura

- `app.py`: API Flask, autenticacao, busca no banco e orquestracao de IA.
- `frontend/`: interface React com login, cache de sessao e painel de consulta.
- `data/`: arquivos de carga e respostas auxiliares.
- `scripts/`: utilitarios de conversao, populacao e teste.
- `docs/`: documentacao do projeto.
- `casos_md/`: base em Markdown mantida para carga/consulta auxiliar.

## Como rodar

1. Configure o `.env` com os dados do PostgreSQL.
2. Crie as tabelas principais:

```powershell
.\.venv\Scripts\python.exe setup_database.py
```

3. Inicie a API:

```powershell
.\.venv\Scripts\python.exe app.py
```

4. Em outro terminal, rode o React:

```powershell
corepack pnpm --dir frontend install
corepack pnpm --dir frontend dev
```

Abra `http://127.0.0.1:5173`.

## IA

A ordem de uso agora e:

1. Ollama local (`OLLAMA_URL` + `OLLAMA_MODEL`).
2. Anthropic, se houver chave valida.
3. OpenAI, se houver chave valida.
4. Resposta local deterministica baseada nos casos encontrados.

A resposta gerada passa por uma segunda etapa de validacao. Se nenhuma IA externa/local estiver disponivel, o app continua respondendo com a base do PostgreSQL.
