import { useState } from "react";
import "./Day9ApiCall.css";

type Document = {
  id: string;
  title: string;
  category: string;
  summary: string;
};

type RequestState = "idle" | "loading" | "success" | "error";

const API_URL = "http://localhost:8002/documents";

export default function Day9ApiCall() {
  const [state, setState] = useState<RequestState>("idle");
  const [documents, setDocuments] = useState<Document[]>([]);
  const [error, setError] = useState("");

  async function callApi() {
    setState("loading");
    setError("");

    try {
      const response = await fetch(API_URL);
      if (!response.ok) {
        throw new Error(`The API returned HTTP ${response.status}.`);
      }

      const result: unknown = await response.json();
      if (
        !Array.isArray(result) ||
        !result.every(
          (document) =>
            typeof document?.id === "string" &&
            typeof document?.title === "string" &&
            typeof document?.category === "string" &&
            typeof document?.summary === "string",
        )
      ) {
        throw new Error("The API returned an invalid documents response.");
      }

      setDocuments(result);
      setState("success");
    } catch (requestError) {
      setState("error");
      setError(
        requestError instanceof TypeError
          ? "The browser could not read the API response. With no CORS middleware or Vite proxy, the browser blocks this cross-origin request."
          : requestError instanceof Error
            ? requestError.message
            : "The request failed unexpectedly.",
      );
    }
  }

  return (
    <main className="day9-api-page">
      <header className="day9-api-topbar">
        <a className="day9-api-brand" href="/" aria-label="Atlas Copilot home">
          <span className="day9-api-mark">A</span>
          <span>Atlas Copilot</span>
        </a>
        <a className="day9-api-back" href="/playground/day9-routes">
          Routes and guard demo
        </a>
      </header>

      <section className="day9-api-content">
        <p className="day9-api-eyebrow">DAY 9 · TRY IT 1</p>
        <h1>Call the API directly</h1>
        <p className="day9-api-lead">
          Fetch saved documents from the backend using its full URL. This first
          pass intentionally uses no CORS middleware and no frontend proxy.
        </p>

        <section className="day9-api-card" aria-label="Direct API call demo">
          <div className="day9-api-request">
            <span className="day9-api-method">GET</span>
            <code>{API_URL}</code>
          </div>
          <button
            className="day9-api-call-button"
            type="button"
            onClick={() => void callApi()}
            disabled={state === "loading"}
          >
            {state === "loading" ? "Calling API…" : "Call backend API"}
          </button>

          <div className="day9-api-response" aria-live="polite">
            {state === "idle" ? (
              <p>Click the button to send a browser request to the backend.</p>
            ) : null}
            {state === "loading" ? <p>Waiting for the backend response…</p> : null}
            {state === "error" ? (
              <div className="day9-api-error" role="alert">
                <strong>Browser could not read the response</strong>
                <p>{error}</p>
                <span>
                  Open DevTools → Console or Network to inspect the request.
                  This is expected for a cross-origin request without CORS.
                </span>
              </div>
            ) : null}
            {state === "success" ? (
              <>
                <p className="day9-api-success">
                  Received {documents.length} saved document(s).
                </p>
                <ul className="day9-api-documents">
                  {documents.map((document) => (
                    <li key={document.id}>
                      <code>{document.id}</code>
                      <span>
                        <strong>{document.title}</strong>
                        <small>
                          {document.category} · {document.summary}
                        </small>
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
          </div>
        </section>

        <aside className="day9-api-note">
          <strong>What this demonstrates</strong>
          The frontend and backend use different origins because they run on
          different ports. The API can respond, but the browser will not expose
          that response to this page until a later CORS or proxy step.
        </aside>
      </section>
    </main>
  );
}
