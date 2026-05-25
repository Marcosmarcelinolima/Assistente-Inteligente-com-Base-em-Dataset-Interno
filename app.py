import os
import platform
import re
import unicodedata
from html import unescape
from pathlib import Path
from typing import Any

# Evita uma consulta WMI do Windows durante o import do pandas em alguns
# ambientes onde platform.machine() falha ou fica bloqueado.
if os.name == "nt":
    platform.machine = lambda: os.environ.get("PROCESSOR_ARCHITECTURE", "AMD64")

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    import faiss
    from sentence_transformers import SentenceTransformer
except ImportError:  # pragma: no cover
    faiss = None
    SentenceTransformer = None

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover
    OpenAI = None


if load_dotenv:
    load_dotenv()


BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = Path(os.getenv("DATASET_PATH", BASE_DIR / "dataset.xlsx"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
RETRIEVAL_ENGINE = os.getenv("RETRIEVAL_ENGINE", "tfidf").lower()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
TOP_K_DEFAULT = int(os.getenv("TOP_K", "4"))
MAX_FIELD_CHARS = int(os.getenv("MAX_FIELD_CHARS", "1200"))

QUESTION_COLUMNS = {
    "pergunta",
    "perguntas",
    "duvida",
    "duvidas",
    "questao",
    "question",
    "numero",
    "texto",
    "conteudo",
    "descricao",
    "primeirocomentario",
    "ultimocomentario",
    "assunto",
}

ANSWER_COLUMNS = {
    "resposta",
    "respostas",
    "answer",
    "solucao",
    "orientacao",
    "retorno",
    "texto",
    "conteudo",
    "descricao",
    "primeirocomentario",
    "ultimocomentario",
}


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2)
    top_k: int = Field(default=TOP_K_DEFAULT, ge=1, le=10)


class Match(BaseModel):
    score: float
    text: str
    answer: str
    source: dict[str, Any]


class ChatResponse(BaseModel):
    answer: str
    matches: list[Match]
    used_openai: bool


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", value)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def clean_value(value: Any) -> str:
    if pd.isna(value):
        return ""
    text = unescape(str(value))
    for _ in range(3):
        if "Ã" not in text and "Â" not in text:
            break
        try:
            text = text.encode("cp1252").decode("utf-8")
        except UnicodeError:
            break
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()[:MAX_FIELD_CHARS]


def compact_text(parts: list[str]) -> str:
    return "\n".join(part for part in parts if part)


class DatasetRetriever:
    def __init__(self, dataset_path: Path, model_name: str, engine: str):
        if not dataset_path.exists():
            raise FileNotFoundError(f"Dataset nao encontrado: {dataset_path}")

        self.dataset_path = dataset_path
        self.engine = engine
        self.rows = self._load_rows()

        if not self.rows:
            raise ValueError("O dataset nao tem linhas textuais para indexar.")

        if self.engine == "embeddings":
            self._build_embedding_index(model_name)
        else:
            self._build_tfidf_index()

    def _build_tfidf_index(self) -> None:
        texts = [row["search_text"] for row in self.rows]
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            strip_accents="unicode",
            ngram_range=(1, 2),
            min_df=1,
            max_features=80000,
        )
        self.matrix = self.vectorizer.fit_transform(texts)

    def _build_embedding_index(self, model_name: str) -> None:
        if not faiss or not SentenceTransformer:
            raise RuntimeError(
                "Instale faiss-cpu e sentence-transformers para usar RETRIEVAL_ENGINE=embeddings."
            )

        self.model = SentenceTransformer(model_name)
        texts = [row["search_text"] for row in self.rows]
        embeddings = self.model.encode(
            texts,
            batch_size=64,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=True,
        ).astype("float32")

        self.index = faiss.IndexFlatIP(embeddings.shape[1])
        self.index.add(embeddings)

    def _load_rows(self) -> list[dict[str, Any]]:
        dataframe = pd.read_excel(self.dataset_path)
        dataframe = dataframe.dropna(how="all")
        dataframe.columns = [normalize_name(str(column)) for column in dataframe.columns]

        text_columns = [
            column
            for column in dataframe.columns
            if dataframe[column].dtype == "object" or dataframe[column].notna().any()
        ]
        question_columns = [column for column in text_columns if column in QUESTION_COLUMNS]
        answer_columns = [column for column in text_columns if column in ANSWER_COLUMNS]
        searchable_columns = question_columns + [
            column for column in text_columns if column not in question_columns
        ]

        rows: list[dict[str, Any]] = []
        for _, record in dataframe.iterrows():
            cleaned_record = {
                column: clean_value(record[column]) for column in dataframe.columns
            }
            source = {
                column: value
                for column in dataframe.columns
                if (value := cleaned_record[column])
            }

            if not source:
                continue

            search_text = compact_text([cleaned_record[column] for column in searchable_columns])
            answer_text = compact_text([cleaned_record[column] for column in answer_columns])

            if not search_text:
                search_text = compact_text(list(source.values()))
            if not answer_text:
                answer_text = search_text

            rows.append(
                {
                    "search_text": search_text,
                    "answer": answer_text,
                    "source": source,
                }
            )

        return rows

    def search(self, question: str, top_k: int) -> list[Match]:
        if self.engine == "embeddings":
            return self._search_embeddings(question, top_k)

        query_vector = self.vectorizer.transform([question])
        scores = cosine_similarity(query_vector, self.matrix).ravel()
        indices = np.argsort(scores)[::-1][: min(top_k, len(self.rows))]

        return [self._match_from_index(index, scores[index]) for index in indices]

    def _search_embeddings(self, question: str, top_k: int) -> list[Match]:
        query_embedding = self.model.encode(
            [question],
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")

        scores, indices = self.index.search(query_embedding, min(top_k, len(self.rows)))

        return [
            self._match_from_index(int(index), score)
            for score, index in zip(scores[0], indices[0])
            if index >= 0
        ]

    def _match_from_index(self, index: int, score: float) -> Match:
        row = self.rows[index]
        return Match(
            score=float(score),
            text=row["search_text"],
            answer=row["answer"],
            source=row["source"],
        )


print("Carregando dataset e criando indice de busca...")
retriever = DatasetRetriever(DATASET_PATH, EMBEDDING_MODEL, RETRIEVAL_ENGINE)
openai_client = OpenAI() if OpenAI and os.getenv("OPENAI_API_KEY") else None
print(f"Pronto. {len(retriever.rows)} registros indexados com {RETRIEVAL_ENGINE}.")

app = FastAPI(title="Chat com Dataset Interno")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(","),
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def build_fallback_answer(matches: list[Match]) -> str:
    if not matches:
        return "Nao encontrei informacoes relacionadas no dataset."
    return matches[0].answer


def build_openai_answer(question: str, matches: list[Match]) -> tuple[str, bool]:
    if not openai_client:
        return build_fallback_answer(matches), False

    context = "\n\n".join(
        f"Trecho {index + 1}:\n{match.answer}" for index, match in enumerate(matches)
    )

    try:
        response = openai_client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Voce e um assistente que responde somente com base no contexto "
                        "recuperado de um dataset interno. Se o contexto nao trouxer a "
                        "resposta, diga que nao encontrou a informacao no dataset."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Pergunta: {question}\n\nContexto do dataset:\n{context}",
                },
            ],
        )
        return response.choices[0].message.content.strip(), True
    except Exception:
        return build_fallback_answer(matches), False


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "records": len(retriever.rows),
        "dataset": str(DATASET_PATH.name),
        "retrieval_engine": RETRIEVAL_ENGINE,
        "openai_enabled": openai_client is not None,
    }


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Informe uma pergunta.")

    matches = retriever.search(question, request.top_k)
    answer, used_openai = build_openai_answer(question, matches)

    return ChatResponse(
        answer=answer,
        matches=matches,
        used_openai=used_openai,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
