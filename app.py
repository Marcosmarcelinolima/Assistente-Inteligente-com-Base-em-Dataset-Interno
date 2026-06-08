import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from urllib import request as urlrequest
from urllib.error import URLError

import psycopg2
from flask import Flask, jsonify, request, send_from_directory

try:
    import anthropic
except Exception:
    anthropic = None

try:
    import openai
except Exception:
    openai = None


BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

app = Flask(__name__, static_folder=None)


def load_env():
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()


def connect_db():
    try:
        return psycopg2.connect(
            host=os.environ.get("DB_HOST", "localhost"),
            database=os.environ.get("DB_NAME", "postgres"),
            user=os.environ.get("DB_USER", "postgres"),
            password=os.environ.get("DB_PASSWORD", ""),
            port=os.environ.get("DB_PORT", "5432"),
        )
    except Exception as exc:
        print(f"Erro ao conectar ao PostgreSQL: {exc}")
        return None


def init_auth_schema():
    conn = connect_db()
    if not conn:
        return
    conn.autocommit = True
    cur = conn.cursor()
    try:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS public.app_users (
                id SERIAL PRIMARY KEY,
                nome VARCHAR(120) NOT NULL,
                email VARCHAR(180) UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                perfil VARCHAR(30) NOT NULL DEFAULT 'suporte',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS public.app_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES public.app_users(id) ON DELETE CASCADE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                last_seen TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                revoked_at TIMESTAMPTZ
            );
            """
        )
    except Exception as exc:
        print(f"Erro ao criar tabelas de autenticação: {exc}")
    finally:
        cur.close()
        conn.close()


init_auth_schema()


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 260_000
    )
    return f"pbkdf2_sha256$260000${salt}${digest.hex()}"


def verify_password(password, stored_hash):
    try:
        algo, rounds, salt, expected = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(rounds)
        ).hex()
        return hmac.compare_digest(digest, expected)
    except Exception:
        return False


def token_digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id):
    token = secrets.token_urlsafe(48)
    conn = connect_db()
    if not conn:
        raise RuntimeError("Banco indisponível para criar sessão.")
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO public.app_sessions (token_hash, user_id) VALUES (%s, %s)",
            (token_digest(token), user_id),
        )
        conn.commit()
        return token
    finally:
        cur.close()
        conn.close()


def get_current_user():
    auth_header = request.headers.get("Authorization", "")
    token = ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None

    conn = connect_db()
    if not conn:
        return None
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT u.id, u.nome, u.email, u.perfil
            FROM public.app_sessions s
            JOIN public.app_users u ON u.id = s.user_id
            WHERE s.token_hash = %s AND s.revoked_at IS NULL
            """,
            (token_digest(token),),
        )
        row = cur.fetchone()
        if not row:
            return None
        cur.execute(
            "UPDATE public.app_sessions SET last_seen = NOW() WHERE token_hash = %s",
            (token_digest(token),),
        )
        conn.commit()
        return {"id": row[0], "nome": row[1], "email": row[2], "perfil": row[3]}
    finally:
        cur.close()
        conn.close()


def login_required(handler):
    @wraps(handler)
    def wrapper(*args, **kwargs):
        if request.method == "OPTIONS":
            return ("", 204)
        user = get_current_user()
        if not user:
            return jsonify({"error": "Faça login para continuar."}), 401
        request.current_user = user
        return handler(*args, **kwargs)

    return wrapper


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin", "")
    if origin.startswith("http://localhost:") or origin.startswith("http://127.0.0.1:"):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.route("/api/register", methods=["POST", "OPTIONS"])
def register():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.json or {}
    nome = (data.get("nome") or "").strip()
    email = (data.get("email") or "").strip().lower()
    senha = data.get("senha") or ""
    perfil = (data.get("perfil") or "suporte").strip().lower()

    if len(nome) < 2:
        return jsonify({"error": "Informe o nome do usuário."}), 400
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return jsonify({"error": "Informe um e-mail válido."}), 400
    if len(senha) < 8:
        return jsonify({"error": "A senha precisa ter pelo menos 8 caracteres."}), 400
    if perfil not in {"suporte", "cliente"}:
        perfil = "suporte"

    conn = connect_db()
    if not conn:
        return jsonify({"error": "Banco de dados indisponível."}), 500
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO public.app_users (nome, email, password_hash, perfil)
            VALUES (%s, %s, %s, %s)
            RETURNING id, nome, email, perfil
            """,
            (nome, email, hash_password(senha), perfil),
        )
        row = cur.fetchone()
        conn.commit()
        token = create_session(row[0])
        return jsonify(
            {"token": token, "user": {"id": row[0], "nome": row[1], "email": row[2], "perfil": row[3]}}
        )
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        return jsonify({"error": "Este e-mail já está cadastrado."}), 409
    finally:
        cur.close()
        conn.close()


@app.route("/api/login", methods=["POST", "OPTIONS"])
def login():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.json or {}
    email = (data.get("email") or "").strip().lower()
    senha = data.get("senha") or ""

    conn = connect_db()
    if not conn:
        return jsonify({"error": "Banco de dados indisponível."}), 500
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, nome, email, password_hash, perfil FROM public.app_users WHERE email = %s",
            (email,),
        )
        row = cur.fetchone()
        if not row or not verify_password(senha, row[3]):
            return jsonify({"error": "E-mail ou senha inválidos."}), 401
        token = create_session(row[0])
        return jsonify(
            {"token": token, "user": {"id": row[0], "nome": row[1], "email": row[2], "perfil": row[4]}}
        )
    finally:
        cur.close()
        conn.close()


@app.route("/api/logout", methods=["POST", "OPTIONS"])
@login_required
def logout():
    if request.method == "OPTIONS":
        return ("", 204)
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.split(" ", 1)[1].strip()
    conn = connect_db()
    if conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE public.app_sessions SET revoked_at = NOW() WHERE token_hash = %s",
            (token_digest(token),),
        )
        conn.commit()
        cur.close()
        conn.close()
    return jsonify({"ok": True})


@app.route("/api/me", methods=["GET"])
@login_required
def me():
    return jsonify({"user": request.current_user})


def normalize_words(query):
    return [w.strip().lower() for w in re.split(r"\W+", query) if len(w.strip()) > 2]


def search_tickets(query, cursor, produto_filtro=None):
    numbers = []
    for part in re.split(r"[\s,;!?]+", query):
        clean_num = re.sub(r"\D", "", part)
        if 4 <= len(clean_num) <= 8:
            numbers.append(clean_num)

    select_cols = (
        "id, id_caso, assunto, status, tipo, resumo_executivo, "
        "problema_relatado, solucao_aplicada, tags, historico_completo"
    )

    if numbers:
        ticket_ids = []
        for num in numbers:
            ticket_ids.append(num)
            if len(num) == 7:
                ticket_ids.append(f"{num[0]}.{num[1:4]}.{num[4:]}")
            elif len(num) == 6:
                ticket_ids.append(f"{num[:3]}.{num[3:]}")
        placeholders = ", ".join(["%s"] * len(ticket_ids))
        where = (
            f"(id IN ({placeholders}) OR REPLACE(id, '.', '') IN ({placeholders}) "
            f"OR id_caso IN ({placeholders}) OR REPLACE(id_caso, '.', '') IN ({placeholders}))"
        )
        params = ticket_ids * 4
        if produto_filtro:
            where += " AND produto = %s"
            params.append(produto_filtro)
        cursor.execute(f"SELECT {select_cols} FROM public.tickets WHERE {where}", params)
        rows = cursor.fetchall()
        if rows:
            return rows

    words = normalize_words(query)
    if not words:
        params = []
        where = ""
        if produto_filtro:
            where = "WHERE produto = %s"
            params.append(produto_filtro)
        cursor.execute(f"SELECT {select_cols} FROM public.tickets {where} LIMIT 5", params)
        return cursor.fetchall()

    conditions = []
    params = []
    for word in words:
        conditions.append(
            "(assunto ILIKE %s OR resumo_executivo ILIKE %s OR problema_relatado ILIKE %s "
            "OR solucao_aplicada ILIKE %s OR tags ILIKE %s OR historico_completo ILIKE %s)"
        )
        params.extend([f"%{word}%"] * 6)
    where = " AND ".join(conditions)
    if produto_filtro:
        where = f"({where}) AND produto = %s"
        params.append(produto_filtro)
    cursor.execute(f"SELECT {select_cols} FROM public.tickets WHERE {where} LIMIT 5", params)
    rows = cursor.fetchall()
    if rows:
        return rows

    score_parts = []
    score_params = []
    for word in words:
        score_parts.append(
            "(CASE WHEN assunto ILIKE %s THEN 3 ELSE 0 END + "
            "CASE WHEN tags ILIKE %s THEN 2 ELSE 0 END + "
            "CASE WHEN resumo_executivo ILIKE %s THEN 1 ELSE 0 END + "
            "CASE WHEN problema_relatado ILIKE %s THEN 1 ELSE 0 END + "
            "CASE WHEN solucao_aplicada ILIKE %s THEN 1 ELSE 0 END)"
        )
        score_params.extend([f"%{word}%"] * 5)
    score_expr = " + ".join(score_parts)
    params = score_params + score_params
    where = f"({score_expr}) > 0"
    if produto_filtro:
        where += " AND produto = %s"
        params.append(produto_filtro)
    cursor.execute(
        f"SELECT {select_cols}, ({score_expr}) AS score FROM public.tickets WHERE {where} ORDER BY score DESC LIMIT 5",
        params,
    )
    return [row[:-1] for row in cursor.fetchall()]


def search_source_code(query, limit=3):
    source_path = os.environ.get("ERP_SOURCE_CODE_PATH", "").strip()
    if not source_path or not os.path.exists(source_path):
        return []

    valid_extensions = {".cs", ".py", ".ts", ".js", ".json", ".txt", ".md"}
    ignored_dirs = {"bin", "obj", "node_modules", "dist", "out", "packages", "__pycache__"}
    stop_words = {"como", "para", "onde", "qual", "pode", "erro", "sistema", "caso", "pedido"}
    keywords = [w for w in normalize_words(query) if len(w) > 3 and w not in stop_words]
    if not keywords:
        return []

    results = []
    for root, dirs, files in os.walk(source_path):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ignored_dirs]
        for filename in files:
            if Path(filename).suffix.lower() not in valid_extensions:
                continue
            path = Path(root) / filename
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            lower = content.lower()
            matched = [kw for kw in keywords if kw in lower]
            if not matched:
                continue
            lines = content.splitlines()
            best_index = 0
            for idx, line in enumerate(lines):
                if any(kw in line.lower() for kw in matched):
                    best_index = idx
                    break
            start = max(0, best_index - 8)
            end = min(len(lines), best_index + 9)
            snippet = "\n".join(
                f"{'->' if i == best_index else '  '} {i + 1:4d} | {lines[i]}" for i in range(start, end)
            )
            results.append(
                {
                    "arquivo": str(path.relative_to(source_path)).replace("\\", "/"),
                    "caminho_completo": str(path).replace("\\", "/"),
                    "linha": best_index + 1,
                    "conteudo_linha": lines[best_index].strip() if lines else "",
                    "snippet": snippet,
                    "score": len(matched),
                }
            )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:limit]


def call_ollama(system_prompt, user_prompt, model=None):
    ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model = model or os.environ.get("OLLAMA_MODEL", "llama3")
    payload = json.dumps(
        {
            "model": model,
            "stream": False,
            "options": {"temperature": 0.1},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
    ).encode("utf-8")
    req = urlrequest.Request(
        f"{ollama_url}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=75) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("message", {}).get("content", "").strip()


def call_anthropic(system_prompt, user_prompt):
    if anthropic is None:
        return ""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        return ""
    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
        max_tokens=1500,
        temperature=0.1,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return response.content[0].text.strip()


def call_openai(system_prompt, user_prompt):
    if openai is None:
        return ""
    api_key = (
        os.environ.get("OPENAI_API_KEY")
        or os.environ.get("CHAVE_OPEN_IA")
        or os.environ.get("CHAVE_OPEN_IA_RODRIGO")
        or ""
    ).strip()
    if not api_key:
        return ""
    client = openai.OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        max_tokens=1500,
        temperature=0.1,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content.strip()


def run_ai(system_prompt, user_prompt, purpose="geração"):
    providers = [
        ("ollama", call_ollama),
        ("anthropic", call_anthropic),
        ("openai", call_openai),
    ]
    errors = []
    for name, provider in providers:
        try:
            result = provider(system_prompt, user_prompt)
            if result:
                return result, name
        except (URLError, TimeoutError, Exception) as exc:
            errors.append(f"{name}: {exc}")
            print(f"Falha na {purpose} via {name}: {exc}")
    return "", "local"


def short_text(value, max_len=520):
    value = (value or "").strip()
    if len(value) <= max_len:
        return value
    return value[:max_len].rsplit(" ", 1)[0].strip() + "..."


def build_local_answer(query, perfil, casos, codigo):
    if not casos:
        body = (
            "Não localizei uma situação idêntica na base de conhecimento.\n\n"
            "Recomendo conferir a mensagem completa apresentada no sistema, o módulo afetado, os parâmetros e permissões "
            "relacionados. Se o erro continuar, envie o passo a passo e uma evidência da tela para análise técnica."
        )
        classification = "SUPORTE NÍVEL 2"
    else:
        first = casos[0]
        corpus = " ".join(
            [
                first.get("assunto", ""),
                first.get("resumo_executivo", ""),
                first.get("problema_relatado", ""),
                first.get("solucao_aplicada", ""),
                first.get("tags", ""),
            ]
        ).lower()
        classification = "CONFIGURAÇÃO"
        if any(term in corpus for term in ["atualiza", "versão", "versao", "patch", "bug", "correção"]):
            classification = "ATUALIZAÇÃO"
        if any(term in corpus for term in ["script", "banco", "sql", "infra", "servidor", "update "]):
            classification = "SUPORTE NÍVEL 2"
        body = (
            f"Encontrei {len(casos)} caso(s) semelhante(s) na base.\n\n"
            f"**Possível causa:** {short_text(first.get('problema_relatado') or first.get('resumo_executivo') or first.get('assunto'))}\n\n"
            f"**Orientação recomendada:** {short_text(first.get('solucao_aplicada') or first.get('resumo_executivo'))}\n\n"
            "**Próximos passos:**\n"
            "- Compare a mensagem de erro com o caso encontrado.\n"
            "- Revise cadastros, permissões e parâmetros do fluxo.\n"
            "- Se houver ajuste técnico, valide em homologação antes de aplicar no cliente."
        )
        if perfil == "suporte":
            refs = []
            for caso in casos[:5]:
                chamado_id = caso.get("id") or ""
                id_caso = caso.get("id_caso") or chamado_id
                if chamado_id:
                    refs.append(
                        f"- [Caso #{chamado_id}](https://useallcloud.com.br/crm/#casos/acompanhamento/{id_caso}) - {short_text(caso.get('assunto'), 140)}"
                    )
            if refs:
                body += "\n\n**Casos de referência:**\n" + "\n".join(refs)
            if codigo:
                body += "\n\n**Código fonte relacionado:**\n" + "\n".join(
                    f"- `{item['arquivo']}` linha aproximada {item['linha']}" for item in codigo[:3]
                )

    if perfil == "suporte":
        body = f"[CLASSIFICAÇÃO: {classification}]\n\n{body}"
    return body


def standardize_answer(answer, perfil):
    answer = re.sub(r"\btickets?\b", "casos", answer, flags=re.IGNORECASE)
    answer = re.sub(r"(\d)\.(\d)", r"\1\2", answer)
    if perfil == "cliente":
        answer = re.sub(r"https?://[^\s)]*useallcloud\.com\.br/crm/[^\s)]*", "", answer)
        answer = re.sub(r"(?:caso|chamado)\s*#?\s*\d+", "situação semelhante", answer, flags=re.IGNORECASE)
        answer = re.sub(r"\[([^\]]*)\]\(\s*\)", r"\1", answer)

    answer = answer.strip()
    if not answer.lower().startswith("olá"):
        answer = "Olá, tudo bem?\n\n" + answer
    closing = (
        "\n\nContamos com sua avaliação referente ao atendimento prestado. "
        "Qualquer dúvida estou à disposição.\n\n"
        "Att,\nMarcos Marcelino\nSuporte E2 CRM"
    )
    if "Marcos Marcelino" not in answer:
        answer += closing
    return answer


def build_prompts(query, perfil, produto, contexto_casos, contexto_codigo):
    common_rules = (
        "Responda em Português do Brasil, com texto claro, direto e cordial.\n"
        "Use apenas informações sustentadas pelos casos de referência e pelo contexto fornecido.\n"
        "Quando não houver evidência suficiente, diga isso claramente e oriente investigação.\n"
        "Nunca use a palavra ticket. Use Caso ou casos.\n"
        "A mensagem final deve seguir este padrão: saudação, resposta objetiva, fechamento com avaliação e assinatura."
    )
    if perfil == "suporte":
        system = (
            "Você é um assistente de suporte técnico nível 2 para ERP.\n"
            "Classifique no topo com exatamente uma tag: [CLASSIFICAÇÃO: CONFIGURAÇÃO], "
            "[CLASSIFICAÇÃO: ATUALIZAÇÃO] ou [CLASSIFICAÇÃO: SUPORTE NÍVEL 2].\n"
            "Inclua causa provável, solução recomendada, próximos passos e, quando citar caso, use link markdown.\n"
            f"{common_rules}"
        )
        user = (
            f"SITUAÇÃO DO USUÁRIO:\n{query}\n\n"
            f"PRODUTO: {produto or 'Todos'}\n\n"
            f"CASOS DE REFERÊNCIA:\n{contexto_casos}\n\n"
            f"CÓDIGO FONTE RELACIONADO:\n{contexto_codigo or 'Nenhum trecho encontrado.'}"
        )
    else:
        system = (
            "Você é um assistente funcional para cliente final de ERP.\n"
            "Não exponha IDs internos, links de CRM, código fonte, tabelas, scripts ou detalhes técnicos internos.\n"
            f"{common_rules}"
        )
        user = (
            f"DÚVIDA DO CLIENTE:\n{query}\n\n"
            f"PRODUTO: {produto or 'Todos'}\n\n"
            f"REFERÊNCIAS FUNCIONAIS:\n{contexto_casos}"
        )
    return system, user


def validate_with_ai(answer, system_prompt, user_prompt, perfil):
    validator_system = (
        "Você é um revisor de qualidade de atendimento. Revise a resposta para deixá-la mais precisa, "
        "cordial, segura e aderente ao contexto. Preserve fatos, não invente solução e mantenha o padrão "
        "de saudação e assinatura. Remova termos internos proibidos para cliente."
    )
    validator_user = (
        f"PERFIL: {perfil}\n\nPROMPT ORIGINAL:\n{system_prompt}\n\nCONTEXTO:\n{user_prompt}\n\n"
        f"RESPOSTA A VALIDAR:\n{answer}\n\n"
        "Devolva somente a resposta final revisada."
    )
    revised, provider = run_ai(validator_system, validator_user, purpose="validação")
    return (revised or answer), provider


@app.route("/api/produtos", methods=["GET"])
@login_required
def list_produtos():
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Erro de conexão com o banco de dados."}), 500
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT DISTINCT produto
            FROM public.tickets
            WHERE produto IS NOT NULL AND produto != ''
            ORDER BY produto
            """
        )
        return jsonify([row[0] for row in cur.fetchall()])
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        cur.close()
        conn.close()


@app.route("/api/search", methods=["POST", "OPTIONS"])
@login_required
def search():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.json or {}
    query = (data.get("query") or "").strip()
    perfil = (data.get("perfil") or request.current_user.get("perfil") or "suporte").strip().lower()
    produto = (data.get("produto") or "").strip()
    if not query:
        return jsonify({"error": "A pesquisa não pode estar vazia."}), 400
    if perfil not in {"suporte", "cliente"}:
        perfil = "suporte"

    conn = connect_db()
    if not conn:
        return jsonify({"error": "Erro de conexão com o banco de dados local."}), 500
    cur = conn.cursor()
    casos = []
    codigo = []
    try:
        rows = search_tickets(query, cur, produto_filtro=produto)
        contexto = []
        for row in rows:
            chamado_id, id_caso, assunto, status, tipo, resumo, problema, solucao, tags, historico = row
            chamado_limpo = re.sub(r"\D", "", chamado_id or "")
            crm_limpo = re.sub(r"\D", "", id_caso or "")
            caso = {
                "id": chamado_limpo if perfil == "suporte" else "",
                "id_caso": crm_limpo if perfil == "suporte" else "",
                "assunto": assunto or "",
                "status": status if perfil == "suporte" else "Resolvido",
                "tipo": tipo if perfil == "suporte" else "",
                "resumo_executivo": resumo or "",
                "problema_relatado": problema or "",
                "solucao_aplicada": solucao or "",
                "tags": tags or "",
                "historico_completo": historico or "" if perfil == "suporte" else "",
            }
            casos.append(caso)
            if perfil == "suporte":
                contexto.append(
                    f"--- CASO {chamado_limpo} (ID CRM: {crm_limpo or chamado_limpo}) ---\n"
                    f"Assunto: {assunto}\nTags: {tags}\nProblema: {problema}\nSolução: {solucao}\nResumo: {resumo}\n"
                )
            else:
                contexto.append(
                    f"--- SITUAÇÃO DE REFERÊNCIA ---\nAssunto: {assunto}\nProblema: {problema}\nSolução funcional: {resumo or solucao}\n"
                )

        contexto_casos = "\n".join(contexto) or "Nenhuma situação semelhante localizada na base."
        contexto_codigo = ""
        if perfil == "suporte":
            codigo = search_source_code(query)
            contexto_codigo = "\n".join(
                f"Arquivo: {item['arquivo']}\nLinha: {item['linha']}\nTrecho:\n{item['snippet']}"
                for item in codigo
            )

        system_prompt, user_prompt = build_prompts(query, perfil, produto, contexto_casos, contexto_codigo)
        answer, generator_provider = run_ai(system_prompt, user_prompt, purpose="geração")
        if not answer:
            answer = build_local_answer(query, perfil, casos, codigo)
            generator_provider = "local"

        answer, validator_provider = validate_with_ai(answer, system_prompt, user_prompt, perfil)
        answer = standardize_answer(answer, perfil)

        return jsonify(
            {
                "query": query,
                "perfil": perfil,
                "produto": produto,
                "diagnostico": answer,
                "casos": casos if perfil == "suporte" else [],
                "codigo_fonte": codigo if perfil == "suporte" else [],
                "providers": {"geracao": generator_provider, "validacao": validator_provider},
            }
        )
    except Exception as exc:
        print(f"Erro ao processar busca: {exc}")
        return jsonify({"error": f"Erro interno no processamento da busca: {exc}"}), 500
    finally:
        cur.close()
        conn.close()


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_react(path):
    if FRONTEND_DIST.exists():
        target = FRONTEND_DIST / path
        if path and target.exists() and target.is_file():
            return send_from_directory(FRONTEND_DIST, path)
        return send_from_directory(FRONTEND_DIST, "index.html")
    return jsonify(
        {
            "message": "Backend ativo. Rode o frontend React em desenvolvimento com: corepack pnpm --dir frontend install && corepack pnpm --dir frontend dev",
            "api": "/api/me",
        }
    )


if __name__ == "__main__":
    print(f"Iniciando API Flask em {datetime.now(timezone.utc).isoformat()}")
    app.run(host="0.0.0.0", debug=True, port=5000)
