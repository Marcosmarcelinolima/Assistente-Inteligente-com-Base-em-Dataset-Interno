# Chat com dataset interno

Este projeto cria um chat em React que consulta o `dataset.xlsx` usando uma API Python.

## Como funciona

1. O backend lê o Excel.
2. As linhas do dataset sao indexadas com TF-IDF por padrao, uma busca textual rapida e local.
3. A pergunta do usuario e comparada com os registros do Excel.
4. Opcionalmente, voce pode usar embeddings com FAISS configurando `RETRIEVAL_ENGINE=embeddings`.
5. Se `OPENAI_API_KEY` estiver no `.env`, a OpenAI redige a resposta usando apenas os trechos encontrados.
6. Se não houver chave/API, o backend retorna o melhor conteúdo encontrado no dataset.

## Backend

```powershell
pip install -r requirements.txt
python app.py
```

A API sobe em `http://127.0.0.1:8000`.

Endpoints:

- `GET /health`
- `POST /chat`

Exemplo:

```json
{
  "question": "Minha pergunta aqui",
  "top_k": 4
}
```

## Frontend

```powershell
cd frontend
corepack pnpm install
corepack pnpm dev
```

O React sobe em `http://localhost:5173`.

## Configuracoes opcionais no `.env`

```env
OPENAI_API_KEY=sua_chave
OPENAI_MODEL=gpt-4o-mini
DATASET_PATH=dataset.xlsx
EMBEDDING_MODEL=all-MiniLM-L6-v2
RETRIEVAL_ENGINE=tfidf
TOP_K=4
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```
