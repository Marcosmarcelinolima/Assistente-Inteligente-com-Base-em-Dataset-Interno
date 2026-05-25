import React from "react";
import { useEffect, useRef, useState } from "react";
import { Bot, Database, Loader2, Send, UserRound } from "lucide-react";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function App() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Digite uma pergunta sobre o dataset interno.",
      matches: [],
    },
  ]);
  const [status, setStatus] = useState("Conectando...");
  const [isLoading, setIsLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    fetch(`${API_URL}/health`)
      .then((response) => response.json())
      .then((data) => {
        const mode = data.openai_enabled ? "OpenAI ativa" : "resposta por busca";
        setStatus(`${data.records} registros indexados - ${data.retrieval_engine} - ${mode}`);
      })
      .catch(() => setStatus("API offline"));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || isLoading) return;

    setQuestion("");
    setIsLoading(true);
    setMessages((current) => [
      ...current,
      { role: "user", content: trimmedQuestion },
    ]);

    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmedQuestion, top_k: 4 }),
      });

      if (!response.ok) {
        throw new Error("Falha ao consultar a API.");
      }

      const data = await response.json();
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: data.answer,
          matches: data.matches || [],
          usedOpenai: data.used_openai,
        },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content:
            "Nao consegui conectar na API. Verifique se o backend Python esta rodando em http://127.0.0.1:8000.",
          matches: [],
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="app-shell">
      <section className="chat-panel">
        <header className="topbar">
          <div>
            <div className="title-row">
              <Database size={22} />
              <h1>Chat Dataset Interno</h1>
            </div>
            <p>{status}</p>
          </div>
        </header>

        <div className="messages" aria-live="polite">
          {messages.map((message, index) => (
            <article className={`message ${message.role}`} key={`${message.role}-${index}`}>
              <div className="avatar" aria-hidden="true">
                {message.role === "assistant" ? <Bot size={18} /> : <UserRound size={18} />}
              </div>
              <div className="bubble">
                <p>{message.content}</p>
                {message.matches?.length > 0 && (
                  <details>
                    <summary>Fontes encontradas no dataset</summary>
                    <div className="matches">
                      {message.matches.slice(0, 3).map((match, matchIndex) => (
                        <div className="match" key={`${match.score}-${matchIndex}`}>
                          <strong>Similaridade: {match.score.toFixed(3)}</strong>
                          <span>{match.answer}</span>
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            </article>
          ))}

          {isLoading && (
            <article className="message assistant">
              <div className="avatar" aria-hidden="true">
                <Bot size={18} />
              </div>
              <div className="bubble loading">
                <Loader2 size={18} />
                Consultando dataset...
              </div>
            </article>
          )}
          <div ref={bottomRef} />
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Pergunte algo sobre os dados internos..."
            rows={2}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                handleSubmit(event);
              }
            }}
          />
          <button type="submit" disabled={isLoading || !question.trim()} aria-label="Enviar pergunta">
            <Send size={18} />
          </button>
        </form>
      </section>
    </main>
  );
}

export default App;
