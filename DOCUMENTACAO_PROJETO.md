O projeto cria um chat parecido com um ChatGPT, mas com respostas baseadas em um dataset interno salvo no arquivo `dataset.xlsx`.

O usuario digita uma pergunta no frontend React. O backend Python recebe essa pergunta, procura os registros mais parecidos dentro do Excel e devolve uma resposta junto com as fontes encontradas no dataset.

## Visao geral da arquitetura

```text
Usuario
  |
  v
Frontend React
  |
  | POST /chat
  v
Backend Python FastAPI
  |
  | Le e indexa dataset.xlsx
  v
Busca no dataset
  |
  | Opcional: usa OpenAI para redigir a resposta
  v
Resposta para o usuario
```

## Estrutura de pastas e arquivos

text
ProjetoPy/
  app.py
  dataset.xlsx
  requirements.txt
  README.md
  DOCUMENTACAO_PROJETO.md
  .env
  .venv/
  __pycache__/
  backend.log
  backend.err.log
  frontend/
    package.json
    index.html
    pnpm-lock.yaml
    pnpm-workspace.yaml
    frontend.log
    frontend.err.log
    src/
      main.jsx
      App.jsx
      styles.css
    dist/
      index.html
      assets/
```

## Pasta raiz: `ProjetoPy`

Esta e a pasta principal do projeto. Ela contem o backend Python, o dataset, a documentacao e a pasta do frontend.

### `app.py`

Arquivo principal do backend.

Ele faz as seguintes tarefas:

- Carrega variaveis de ambiente do `.env`.
- Le o arquivo `dataset.xlsx`.
- Limpa textos vazios, HTML e alguns problemas de encoding.
- Cria um indice de busca usando TF-IDF por padrao.
- Expõe uma API HTTP com FastAPI.
- Recebe perguntas no endpoint `/chat`.
- Retorna a resposta e os registros encontrados no dataset.
- Opcionalmente usa a OpenAI para redigir uma resposta melhor com base nos trechos recuperados.

### `dataset.xlsx`

Arquivo Excel com os dados internos.

O backend usa esse arquivo como base de conhecimento. Cada linha do Excel vira um registro pesquisavel. Colunas como `TEXTO`, `DESCRICAO`, `PRIMEIROCOMENTARIO` e `ULTIMOCOMENTARIO` sao usadas para montar o conteudo pesquisavel e a resposta.

### `requirements.txt`

Lista das bibliotecas Python necessarias para rodar o backend.

Principais dependencias:

- `fastapi`: cria a API.
- `uvicorn`: executa o servidor da API.
- `pandas`: le o Excel.
- `openpyxl`: permite ao pandas abrir arquivos `.xlsx`.
- `scikit-learn`: cria a busca TF-IDF.
- `numpy`: auxilia nos calculos numericos.
- `openai`: permite chamar a API da OpenAI.
- `python-dotenv`: le configuracoes do arquivo `.env`.
- `faiss-cpu` e `sentence-transformers`: usados caso voce escolha busca por embeddings.

### `.env`

Arquivo de configuracao local.

Ele pode guardar informacoes como:

```env
OPENAI_API_KEY=sua_chave
OPENAI_MODEL=gpt-4o-mini
DATASET_PATH=dataset.xlsx
RETRIEVAL_ENGINE=tfidf
TOP_K=4
```

Importante: esse arquivo normalmente nao deve ser enviado para repositorios publicos, porque pode conter chave de API.

### `.venv/`

Ambiente virtual Python.

Ele guarda as bibliotecas instaladas apenas para este projeto, evitando misturar dependencias com outros projetos da maquina.

### `README.md`

Documento curto com instrucoes rapidas para instalar e rodar o projeto.

### `DOCUMENTACAO_PROJETO.md`

Este documento. Ele explica o projeto com mais detalhes.

### `backend.log` e `backend.err.log`

Arquivos de log criados quando o backend e iniciado em segundo plano.

- `backend.log`: saida normal do servidor.
- `backend.err.log`: erros do servidor.

### `__pycache__/`

Pasta criada automaticamente pelo Python para guardar arquivos compilados temporarios.

Ela nao faz parte da regra de negocio do projeto.

## Pasta `frontend`

Esta pasta contem a aplicacao React, responsavel pela interface visual do chat.

### `frontend/package.json`

Arquivo de configuracao do frontend.

Ele define os scripts:

```json
"dev": "vite --host 127.0.0.1"
"build": "vite build"
"preview": "vite preview --host 127.0.0.1"
```

Tambem lista as bibliotecas usadas:

- `react`: biblioteca para criar interfaces.
- `react-dom`: conecta React ao HTML da pagina.
- `vite`: servidor e ferramenta de build do frontend.
- `lucide-react`: biblioteca de icones.
- `@vitejs/plugin-react`: plugin do Vite para React.

### `frontend/index.html`

HTML base do frontend.

Ele contem uma div principal:

```html
<div id="root"></div>
```

O React usa essa div como ponto de montagem da aplicacao.

### `frontend/src/`

Pasta com o codigo fonte real do frontend.

### `frontend/src/main.jsx`

Arquivo de entrada do React.

Ele importa o componente principal `App`, importa o CSS e renderiza a aplicacao dentro da div `root`.

Trecho principal:

```jsx
createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

Explicacao:

- `document.getElementById("root")`: encontra a div do `index.html`.
- `createRoot(...)`: cria a raiz do React.
- `<App />`: carrega o componente principal da aplicacao.
- `React.StrictMode`: ajuda a identificar problemas durante o desenvolvimento.

### `frontend/src/App.jsx`

Componente principal da tela de chat.

Ele controla:

- O texto digitado pelo usuario.
- A lista de mensagens.
- O status da API.
- O carregamento enquanto a pergunta esta sendo processada.
- A chamada HTTP para o backend.
- A exibicao das fontes encontradas no dataset.

Principais estados:

```jsx
const [question, setQuestion] = useState("");
const [messages, setMessages] = useState([...]);
const [status, setStatus] = useState("Conectando...");
const [isLoading, setIsLoading] = useState(false);
```

Explicacao:

- `question`: guarda o texto que o usuario digitou.
- `messages`: guarda todas as mensagens do chat.
- `status`: mostra se a API esta online e quantos registros foram indexados.
- `isLoading`: indica se o sistema esta aguardando resposta da API.

Consulta ao status da API:

```jsx
fetch(`${API_URL}/health`)
```

Esse trecho chama o endpoint `/health` para verificar se o backend esta rodando.

Envio da pergunta:

```jsx
fetch(`${API_URL}/chat`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ question: trimmedQuestion, top_k: 4 }),
});
```

Esse trecho envia a pergunta para o backend.

Campos enviados:

- `question`: pergunta do usuario.
- `top_k`: quantidade de registros mais parecidos que o backend deve buscar.

### `frontend/src/styles.css`

Arquivo com toda a aparencia do chat.

Ele define:

- Cores.
- Tamanho da tela.
- Layout do painel.
- Estilo das mensagens.
- Estilo do campo de texto.
- Estilo do botao de envio.
- Responsividade para telas menores.

Classes principais:

- `.app-shell`: area geral da pagina.
- `.chat-panel`: painel central do chat.
- `.topbar`: cabecalho.
- `.messages`: area onde as mensagens aparecem.
- `.message`: estrutura de cada mensagem.
- `.bubble`: balao de texto.
- `.composer`: area inferior com textarea e botao.
- `.matches`: area de fontes encontradas no dataset.

### `frontend/dist/`

Pasta gerada automaticamente quando roda:

```powershell
corepack pnpm build
```

Ela contem a versao final otimizada do frontend para publicacao.

Normalmente voce nao edita arquivos dentro de `dist` manualmente.

### `frontend/node_modules/`

Pasta criada apos instalar dependencias do frontend.

Ela contem as bibliotecas baixadas pelo `pnpm`.

Normalmente nao deve ser editada manualmente.

## Explicacao detalhada do backend `app.py`

### Imports iniciais

```python
import os
import platform
import re
import unicodedata
from html import unescape
from pathlib import Path
from typing import Any
```

Esses imports sao bibliotecas padrao do Python.

Eles servem para:

- `os`: acessar variaveis de ambiente.
- `platform`: corrigir um problema especifico no Windows ao importar pandas.
- `re`: trabalhar com expressoes regulares.
- `unicodedata`: remover acentos dos nomes das colunas.
- `unescape`: limpar entidades HTML.
- `Path`: trabalhar com caminhos de arquivos.
- `Any`: tipagem generica.

### Correcao para Windows

```python
if os.name == "nt":
    platform.machine = lambda: os.environ.get("PROCESSOR_ARCHITECTURE", "AMD64")
```

Esse trecho evita um erro no Windows durante o import do pandas.

Em alguns ambientes, o `pandas` chama `platform.machine()`, que pode tentar consultar informacoes do Windows via WMI. Essa consulta pode falhar. O codigo substitui essa chamada por uma resposta simples, usando a arquitetura do processador.

### Imports de bibliotecas externas

```python
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
```

Funcao de cada biblioteca:

- `numpy`: ordenacao e calculos numericos.
- `pandas`: leitura do Excel.
- `FastAPI`: criacao da API.
- `HTTPException`: retorno de erro HTTP.
- `CORSMiddleware`: permite que o React acesse a API mesmo estando em outra porta.
- `BaseModel` e `Field`: validacao dos dados recebidos e enviados pela API.
- `TfidfVectorizer`: transforma textos em vetores numericos.
- `cosine_similarity`: calcula similaridade entre pergunta e registros.

### Imports opcionais

```python
try:
    import faiss
    from sentence_transformers import SentenceTransformer
except ImportError:
    faiss = None
    SentenceTransformer = None
```

Essas bibliotecas sao usadas apenas se voce configurar:

```env
RETRIEVAL_ENGINE=embeddings
```

Como o padrao atual e `tfidf`, o sistema funciona mesmo sem usar embeddings.

### Carregamento do `.env`

```python
if load_dotenv:
    load_dotenv()
```

Esse trecho carrega variaveis do arquivo `.env`, como `OPENAI_API_KEY`, `TOP_K` e `DATASET_PATH`.

### Configuracoes principais

```python
BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = Path(os.getenv("DATASET_PATH", BASE_DIR / "dataset.xlsx"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
RETRIEVAL_ENGINE = os.getenv("RETRIEVAL_ENGINE", "tfidf").lower()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
TOP_K_DEFAULT = int(os.getenv("TOP_K", "4"))
MAX_FIELD_CHARS = int(os.getenv("MAX_FIELD_CHARS", "1200"))
```

Essas variaveis controlam o comportamento do backend.

- `BASE_DIR`: pasta onde esta o `app.py`.
- `DATASET_PATH`: caminho do Excel.
- `EMBEDDING_MODEL`: modelo usado se a busca for por embeddings.
- `RETRIEVAL_ENGINE`: tipo de busca. Padrao: `tfidf`.
- `OPENAI_MODEL`: modelo OpenAI usado para redigir respostas.
- `TOP_K_DEFAULT`: quantidade padrao de resultados buscados.
- `MAX_FIELD_CHARS`: limite de caracteres lidos por campo do Excel.

### Colunas consideradas importantes

```python
QUESTION_COLUMNS = {...}
ANSWER_COLUMNS = {...}
```

Esses conjuntos informam quais colunas do Excel devem ser priorizadas.

- `QUESTION_COLUMNS`: colunas usadas para pesquisar.
- `ANSWER_COLUMNS`: colunas usadas para montar a resposta.

Se o Excel tiver outras colunas, o sistema ainda pode usa-las como apoio.

### Modelos de dados da API

```python
class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2)
    top_k: int = Field(default=TOP_K_DEFAULT, ge=1, le=10)
```

Esse modelo valida a entrada do `/chat`.

Ele exige:

- `question`: texto com pelo menos 2 caracteres.
- `top_k`: numero entre 1 e 10.

```python
class Match(BaseModel):
    score: float
    text: str
    answer: str
    source: dict[str, Any]
```

Esse modelo representa uma fonte encontrada no dataset.

Campos:

- `score`: nivel de similaridade.
- `text`: texto usado na busca.
- `answer`: trecho retornado como resposta.
- `source`: linha original limpa, com as colunas do Excel.

```python
class ChatResponse(BaseModel):
    answer: str
    matches: list[Match]
    used_openai: bool
```

Esse modelo representa a resposta final da API.

Campos:

- `answer`: resposta exibida ao usuario.
- `matches`: fontes encontradas no dataset.
- `used_openai`: indica se a resposta foi gerada pela OpenAI.

### Funcao `normalize_name`

```python
def normalize_name(value: str) -> str:
```

Essa funcao padroniza nomes de colunas do Excel.

Exemplo:

```text
PRIMEIRO COMENTARIO -> primeiro_comentario
Descrição -> descricao
```

Ela ajuda o sistema a reconhecer colunas mesmo que venham com acentos, espacos ou letras maiusculas.

### Funcao `clean_value`

```python
def clean_value(value: Any) -> str:
```

Essa funcao limpa valores vindos do Excel.

Ela faz:

- Remove valores vazios.
- Converte o valor para texto.
- Corrige alguns problemas de encoding.
- Remove tags HTML, como `<p>` e `<div>`.
- Troca quebras e espacos repetidos por um unico espaco.
- Limita o tamanho do texto por campo.

### Funcao `compact_text`

```python
def compact_text(parts: list[str]) -> str:
```

Recebe uma lista de textos e junta apenas os que nao estao vazios.

Ela e usada para montar:

- O texto pesquisavel.
- O texto da resposta.

### Classe `DatasetRetriever`

Essa e a classe mais importante do backend.

Ela cuida de:

- Ler o dataset.
- Preparar as linhas.
- Criar o indice de busca.
- Procurar os registros mais parecidos com a pergunta.

#### Metodo `__init__`

```python
def __init__(self, dataset_path: Path, model_name: str, engine: str):
```

Esse metodo e executado quando a classe e criada.

Ele:

1. Verifica se o dataset existe.
2. Guarda o tipo de motor de busca.
3. Carrega as linhas do Excel.
4. Verifica se ha dados.
5. Cria o indice TF-IDF ou embeddings.

#### Metodo `_load_rows`

```python
def _load_rows(self) -> list[dict[str, Any]]:
```

Esse metodo le o Excel e transforma cada linha em um dicionario.

Passos:

1. Le `dataset.xlsx` com pandas.
2. Remove linhas totalmente vazias.
3. Padroniza nomes das colunas.
4. Identifica colunas textuais.
5. Prioriza colunas de pergunta e resposta.
6. Limpa os valores de cada linha.
7. Monta `search_text`, `answer` e `source`.

Cada linha final fica assim:

```python
{
    "search_text": "texto usado para busca",
    "answer": "texto usado como resposta",
    "source": {
        "coluna": "valor original limpo"
    }
}
```

#### Metodo `_build_tfidf_index`

```python
def _build_tfidf_index(self) -> None:
```

Cria o indice TF-IDF.

TF-IDF e uma tecnica de busca textual. Ela mede quais palavras sao importantes em cada documento.

Exemplo simples:

- Se o usuario pergunta "CRM Mapas Google", o sistema procura registros que tenham essas palavras ou combinacoes parecidas.

Configuracoes importantes:

- `lowercase=True`: ignora diferenca entre maiusculas e minusculas.
- `strip_accents="unicode"`: ignora acentos na busca.
- `ngram_range=(1, 2)`: considera palavras sozinhas e pares de palavras.
- `max_features=80000`: limita o numero de termos no indice.

#### Metodo `_build_embedding_index`

```python
def _build_embedding_index(self, model_name: str) -> None:
```

Cria um indice por embeddings usando `sentence-transformers` e `faiss`.

Essa opcao e mais semantica, mas pode demorar mais e exigir download de modelo.

Ela so e usada quando:

```env
RETRIEVAL_ENGINE=embeddings
```

#### Metodo `search`

```python
def search(self, question: str, top_k: int) -> list[Match]:
```

Recebe a pergunta do usuario e retorna os registros mais parecidos.

Se o motor for `embeddings`, chama `_search_embeddings`.

Se for `tfidf`, faz:

1. Transforma a pergunta em vetor.
2. Compara a pergunta com todos os registros.
3. Ordena os resultados por similaridade.
4. Retorna os melhores.

#### Metodo `_match_from_index`

```python
def _match_from_index(self, index: int, score: float) -> Match:
```

Converte uma linha encontrada em objeto `Match`, que sera enviado para o frontend.

### Criacao do indice ao iniciar o backend

```python
print("Carregando dataset e criando indice de busca...")
retriever = DatasetRetriever(DATASET_PATH, EMBEDDING_MODEL, RETRIEVAL_ENGINE)
openai_client = OpenAI() if OpenAI and os.getenv("OPENAI_API_KEY") else None
print(f"Pronto. {len(retriever.rows)} registros indexados com {RETRIEVAL_ENGINE}.")
```

Quando o backend inicia:

1. Ele le o Excel.
2. Cria o indice de busca.
3. Verifica se existe chave da OpenAI.
4. Mostra quantos registros foram indexados.

### Criacao da API

```python
app = FastAPI(title="Chat com Dataset Interno")
```

Cria a aplicacao FastAPI.

### Configuracao de CORS

```python
app.add_middleware(
    CORSMiddleware,
    ...
)
```

CORS permite que o frontend acesse o backend mesmo estando em outra porta.

Exemplo:

- Frontend: `http://127.0.0.1:5176`
- Backend: `http://127.0.0.1:8000`

Sem CORS, o navegador bloqueia a chamada.

O projeto permite portas locais dinamicas com:

```python
allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+"
```

### Funcao `build_fallback_answer`

```python
def build_fallback_answer(matches: list[Match]) -> str:
```

Se nao usar OpenAI ou se a OpenAI falhar, essa funcao retorna a melhor resposta encontrada diretamente no dataset.

### Funcao `build_openai_answer`

```python
def build_openai_answer(question: str, matches: list[Match]) -> tuple[str, bool]:
```

Essa funcao tenta usar OpenAI para redigir uma resposta melhor.

Ela recebe:

- A pergunta do usuario.
- Os trechos mais parecidos encontrados no dataset.

A instrucao enviada para a OpenAI diz que ela deve responder somente com base no contexto recuperado.

Se a OpenAI falhar por chave, internet, limite ou outro erro, o sistema usa o fallback.

### Endpoint `/health`

```python
@app.get("/health")
def health() -> dict[str, Any]:
```

Endpoint usado para verificar se a API esta online.

Resposta esperada:

```json
{
  "status": "ok",
  "records": 31825,
  "dataset": "dataset.xlsx",
  "retrieval_engine": "tfidf",
  "openai_enabled": true
}
```

### Endpoint `/chat`

```python
@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
```

Endpoint principal do projeto.

Fluxo:

1. Recebe a pergunta.
2. Remove espacos extras.
3. Valida se existe pergunta.
4. Busca os registros mais parecidos no dataset.
5. Tenta gerar resposta com OpenAI.
6. Se nao conseguir, retorna a melhor resposta do dataset.
7. Envia resposta e fontes ao frontend.

### Inicializacao do servidor

```python
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
```

Esse trecho permite iniciar a API com:

```powershell
.\.venv\Scripts\python.exe app.py
```

A API fica disponivel em:

```text
http://127.0.0.1:8000
```

## Explicacao do fluxo completo de uma pergunta

1. O usuario abre o frontend React.
2. O React chama `/health` para saber se a API esta online.
3. O usuario digita uma pergunta.
4. O React envia a pergunta para `/chat`.
5. O backend transforma a pergunta em vetor TF-IDF.
6. O backend compara a pergunta com os registros do Excel.
7. O backend seleciona os registros mais parecidos.
8. Se houver OpenAI configurada, a OpenAI recebe os trechos e redige a resposta.
9. Se nao houver OpenAI ou ocorrer erro, o backend usa a melhor resposta encontrada.
10. O React exibe a resposta e permite abrir as fontes encontradas.

## Endpoints da API

### `GET /health`

Serve para verificar se a API esta funcionando.

Exemplo:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/health
```

### `POST /chat`

Serve para enviar uma pergunta.

Exemplo:

```powershell
$body = @{
  question = "CRM Mapas Google"
  top_k = 4
} | ConvertTo-Json

Invoke-RestMethod -Uri http://127.0.0.1:8000/chat -Method Post -ContentType "application/json" -Body $body
```

## Como rodar o projeto

### 1. Rodar backend

No PowerShell:

```powershell
cd "C:\Users\marcos.lima\Documents\Projeto IA Faculdade\ProjetoPy"
.\.venv\Scripts\python.exe app.py
```

Espere aparecer:

```text
Pronto. 31825 registros indexados com tfidf.
Uvicorn running on http://127.0.0.1:8000
```

### 2. Rodar frontend

Em outro terminal:

```powershell
cd "C:\Users\marcos.lima\Documents\Projeto IA Faculdade\ProjetoPy\frontend"
corepack pnpm dev
```

Abra o endereco mostrado pelo Vite, por exemplo:

```text
http://127.0.0.1:5173
```

ou outra porta, como:

```text
http://127.0.0.1:5176
```

O backend foi configurado para aceitar portas locais dinamicas.

## Erros comuns e solucao

### Erro: porta 8000 ja esta em uso

Mensagem:

```text
error while attempting to bind on address ('127.0.0.1', 8000)
```

Significa que ja existe outro backend rodando.

Para encontrar:

```powershell
netstat -ano | findstr :8000
```

Para parar:

```powershell
Stop-Process -Id NUMERO_DO_PID -Force
```

### Erro: nao conseguiu conectar na API

Pode acontecer se:

- O backend nao esta rodando.
- O backend ainda esta carregando o Excel.
- A porta do backend mudou.
- O navegador esta usando cache antigo.

Solucoes:

1. Confirme se o backend mostra `Uvicorn running`.
2. Acesse `http://127.0.0.1:8000/health`.
3. Atualize o frontend com `Ctrl + F5`.

### Erro CORS em `OPTIONS /chat`

Esse erro acontece quando o frontend esta em uma porta nao permitida pelo backend.

O projeto foi ajustado para aceitar:

```text
http://localhost:qualquer_porta
http://127.0.0.1:qualquer_porta
```

Depois de alterar o backend, sempre reinicie o `app.py`.

## Diferenca entre TF-IDF e embeddings

### TF-IDF

E o modo padrao.

Vantagens:

- Rapido.
- Funciona localmente.
- Nao precisa baixar modelo.
- Bom para procurar palavras e termos especificos.

Desvantagens:

- Entende menos contexto semantico.

### Embeddings

Modo opcional.

Para ativar:

```env
RETRIEVAL_ENGINE=embeddings
```

Vantagens:

- Entende melhor significado e contexto.
- Pode achar respostas parecidas mesmo com palavras diferentes.

Desvantagens:

- Demora mais para indexar.
- Pode precisar baixar modelo.
- Usa mais memoria e processamento.

## Papel da OpenAI no projeto

A busca no dataset e feita pelo backend local.

A OpenAI, quando configurada, nao substitui o dataset. Ela apenas recebe os trechos encontrados e escreve uma resposta mais natural.

Se a OpenAI nao estiver disponivel, o projeto continua funcionando com a resposta direta do dataset.

## Resumo final

O projeto e dividido em duas partes:

- Backend Python: le o Excel, cria indice de busca e responde perguntas.
- Frontend React: mostra a interface de chat e conversa com a API.

O arquivo mais importante do backend e `app.py`.

O arquivo mais importante do frontend e `frontend/src/App.jsx`.

O arquivo `dataset.xlsx` e a base de conhecimento do sistema.

O fluxo principal e:

```text
Pergunta do usuario -> React -> FastAPI -> Busca no Excel -> Resposta -> React
```
