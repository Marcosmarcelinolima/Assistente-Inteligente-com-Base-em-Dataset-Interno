import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  LogOut,
  Search,
  ShieldCheck,
  UserPlus,
} from "lucide-react";
import "./styles.css";

const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:5000";
const TOKEN_KEY = "suporte-e2-session-token";

function apiFetch(path, options = {}) {
  const token = localStorage.getItem(TOKEN_KEY);
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  return fetch(`${API_BASE}${path}`, { ...options, headers });
}

function parseInline(text) {
  const parts = [];
  const regex = /\[([^\]]+)\]\((https?:\/\/[^)]+)\)|\*\*([^*]+)\*\*|`([^`]+)`/g;
  let last = 0;
  let match;
  while ((match = regex.exec(text))) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    if (match[1]) {
      parts.push(
        <a key={match.index} href={match[2]} target="_blank" rel="noreferrer">
          {match[1]}
        </a>,
      );
    } else if (match[3]) {
      parts.push(<strong key={match.index}>{match[3]}</strong>);
    } else if (match[4]) {
      parts.push(<code key={match.index}>{match[4]}</code>);
    }
    last = regex.lastIndex;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

function Markdown({ text }) {
  const blocks = (text || "").split(/\n{2,}/).filter(Boolean);
  return (
    <div className="markdown">
      {blocks.map((block, index) => {
        const lines = block.split("\n");
        if (lines.every((line) => line.trim().startsWith("- "))) {
          return (
            <ul key={index}>
              {lines.map((line, lineIndex) => (
                <li key={lineIndex}>{parseInline(line.replace(/^\s*-\s*/, ""))}</li>
              ))}
            </ul>
          );
        }
        if (block.startsWith("[CLASSIFICAÇÃO:")) {
          return null;
        }
        return <p key={index}>{parseInline(block)}</p>;
      })}
    </div>
  );
}

function AuthScreen({ onAuth }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ nome: "", email: "", senha: "", perfil: "suporte" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/${mode === "login" ? "login" : "register"}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Não foi possível autenticar.");
      localStorage.setItem(TOKEN_KEY, data.token);
      onAuth(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-shell">
      <section className="auth-panel">
        <div className="brand-row">
          <ShieldCheck aria-hidden="true" />
          <div>
            <h1>Suporte E2 CRM</h1>
            <p>Central inteligente de atendimento</p>
          </div>
        </div>

        <div className="segmented" role="tablist" aria-label="Modo de acesso">
          <button className={mode === "login" ? "active" : ""} onClick={() => setMode("login")} type="button">
            Entrar
          </button>
          <button className={mode === "register" ? "active" : ""} onClick={() => setMode("register")} type="button">
            Criar usuário
          </button>
        </div>

        <form onSubmit={submit} className="auth-form">
          {mode === "register" && (
            <label>
              Nome
              <input
                value={form.nome}
                onChange={(event) => setForm({ ...form, nome: event.target.value })}
                autoComplete="name"
                required
              />
            </label>
          )}
          <label>
            E-mail
            <input
              type="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
              autoComplete="email"
              required
            />
          </label>
          <label>
            Senha
            <input
              type="password"
              minLength={8}
              value={form.senha}
              onChange={(event) => setForm({ ...form, senha: event.target.value })}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              required
            />
          </label>
          {mode === "register" && (
            <label>
              Perfil
              <select value={form.perfil} onChange={(event) => setForm({ ...form, perfil: event.target.value })}>
                <option value="suporte">Suporte</option>
                <option value="cliente">Cliente</option>
              </select>
            </label>
          )}
          {error && <div className="error-box">{error}</div>}
          <button className="primary-btn" disabled={loading} type="submit">
            {mode === "register" ? <UserPlus size={18} /> : <ShieldCheck size={18} />}
            {loading ? "Validando..." : mode === "register" ? "Cadastrar e entrar" : "Entrar"}
          </button>
        </form>
      </section>
    </main>
  );
}

function ExpandableCard({ title, meta, children }) {
  const [open, setOpen] = useState(false);
  return (
    <article className="reference-card">
      <button className="reference-head" onClick={() => setOpen(!open)} type="button">
        <div>
          <h4>{title}</h4>
          <span>{meta}</span>
        </div>
        {open ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
      </button>
      {open && <div className="reference-body">{children}</div>}
    </article>
  );
}

function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);
  const [query, setQuery] = useState("");
  const [perfil, setPerfil] = useState("suporte");
  const [produto, setProduto] = useState("");
  const [produtos, setProdutos] = useState([]);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    async function restoreSession() {
      const token = localStorage.getItem(TOKEN_KEY);
      if (!token) {
        setChecking(false);
        return;
      }
      try {
        const response = await apiFetch("/api/me");
        if (!response.ok) throw new Error();
        const data = await response.json();
        setUser(data.user);
        setPerfil(data.user.perfil || "suporte");
      } catch {
        localStorage.removeItem(TOKEN_KEY);
      } finally {
        setChecking(false);
      }
    }
    restoreSession();
  }, []);

  useEffect(() => {
    if (!user) return;
    apiFetch("/api/produtos")
      .then((response) => (response.ok ? response.json() : []))
      .then(setProdutos)
      .catch(() => setProdutos([]));
  }, [user]);

  const classification = useMemo(() => {
    const match = result?.diagnostico?.match(/\[CLASSIFICAÇÃO:\s*([^\]]+)\]/i);
    return match ? match[1].trim().toUpperCase() : "VALIDADO";
  }, [result]);

  async function submit(event) {
    event.preventDefault();
    if (!query.trim()) return;
    setError("");
    setLoading(true);
    setResult(null);
    try {
      const response = await apiFetch("/api/search", {
        method: "POST",
        body: JSON.stringify({ query, perfil, produto }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Erro ao consultar a IA.");
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function logout() {
    await apiFetch("/api/logout", { method: "POST" }).catch(() => null);
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setResult(null);
    setQuery("");
  }

  if (checking) return <div className="boot">Validando sessão...</div>;
  if (!user) return <AuthScreen onAuth={(newUser) => { setUser(newUser); setPerfil(newUser.perfil || "suporte"); }} />;

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand-row compact">
          <Bot aria-hidden="true" />
          <div>
            <h1>Suporte E2 CRM</h1>
            <p>Logado como {user.nome}</p>
          </div>
        </div>
        <button className="ghost-btn" onClick={logout} type="button" title="Sair">
          <LogOut size={18} />
          Sair
        </button>
      </header>

      <form className="search-panel" onSubmit={submit}>
        <div className="filters-row">
          <label>
            Perfil
            <select value={perfil} onChange={(event) => setPerfil(event.target.value)}>
              <option value="suporte">Suporte Nível 2</option>
              <option value="cliente">Cliente final</option>
            </select>
          </label>
          <label>
            Produto
            <select value={produto} onChange={(event) => setProduto(event.target.value)}>
              <option value="">Todos</option>
              {produtos.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label className="query-label">
          Situação ou erro no ERP
          <textarea
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Ex: erro ao gerar nota, saldo negativo ao faturar pedido..."
            rows={4}
            required
          />
        </label>
        {error && <div className="error-box">{error}</div>}
        <div className="actions-row">
          <button className="primary-btn" disabled={loading} type="submit">
            <Search size={18} />
            {loading ? "Gerando e validando..." : "Pesquisar com IA"}
          </button>
          {result && (
            <button className="ghost-btn" onClick={() => { setResult(null); setQuery(""); }} type="button">
              Nova conversa
            </button>
          )}
        </div>
      </form>

      {loading && (
        <section className="loading-box">
          <div className="spinner" />
          <p>Consultando base, gerando resposta e validando com segunda IA...</p>
        </section>
      )}

      {result && (
        <section className="results">
          <article className={`answer-card class-${classification.toLowerCase().replace(/\s+/g, "-")}`}>
            <div className="answer-head">
              <div>
                <span className="eyebrow">Resposta validada</span>
                <h2>{classification}</h2>
              </div>
              <span className="provider-pill">
                <CheckCircle2 size={14} />
                {result.providers?.geracao || "local"} / {result.providers?.validacao || "local"}
              </span>
            </div>
            <Markdown text={result.diagnostico} />
          </article>

          {result.casos?.length > 0 && (
            <section className="references">
              <h3>Casos usados como referência</h3>
              {result.casos.map((caso) => (
                <ExpandableCard
                  key={`${caso.id}-${caso.assunto}`}
                  title={caso.id ? `#${caso.id} - ${caso.assunto}` : caso.assunto}
                  meta={`${caso.tipo || "Caso"} | ${caso.status || "Sem status"}`}
                >
                  <p><strong>Problema:</strong> {caso.problema_relatado || "Sem detalhamento."}</p>
                  <p><strong>Solução:</strong> {caso.solucao_aplicada || "Sem solução documentada."}</p>
                  <p><strong>Resumo:</strong> {caso.resumo_executivo || "Sem resumo."}</p>
                  {caso.id_caso && (
                    <a href={`https://useallcloud.com.br/crm/#casos/acompanhamento/${caso.id_caso}`} target="_blank" rel="noreferrer">
                      Abrir caso no CRM
                    </a>
                  )}
                </ExpandableCard>
              ))}
            </section>
          )}

          {result.codigo_fonte?.length > 0 && (
            <section className="references">
              <h3>Código fonte relacionado</h3>
              {result.codigo_fonte.map((item) => (
                <ExpandableCard key={`${item.arquivo}-${item.linha}`} title={item.arquivo} meta={`Linha ${item.linha}`}>
                  <pre>{item.snippet}</pre>
                </ExpandableCard>
              ))}
            </section>
          )}
        </section>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
