import { useEffect, useRef, useState } from "react";
import "./Day8Cors.css";

type DocumentItem = {
  id: string;
  title: string;
  category: string;
  summary: string;
};

type RequestMode = "direct" | "proxy";
type RequestState = "idle" | "loading" | "success" | "error";
type RequestAction = "list" | "search";

const API_ORIGIN = "http://localhost:8000";

const documents: DocumentItem[] = [
  {
    id: "account-access",
    title: "Getting back into your account",
    category: "Account access",
    summary: "Reset your password and troubleshoot sign-in issues.",
  },
  {
    id: "billing-basics",
    title: "Understanding your latest invoice",
    category: "Billing",
    summary: "Find your billing period, payment method, and invoice details.",
  },
];

export default function Day8Cors() {
  const [mode, setMode] = useState<RequestMode>("direct");
  const [state, setState] = useState<RequestState>("idle");
  const [action, setAction] = useState<RequestAction>("list");
  const [items, setItems] = useState<DocumentItem[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [requestUrl, setRequestUrl] = useState("");
  const [lastStatus, setLastStatus] = useState<number | null>(null);
  const activeRequest = useRef<AbortController | null>(null);

  useEffect(
    () => () => {
      activeRequest.current?.abort();
    },
    [],
  );

  async function requestDocuments(nextAction: RequestAction) {
    if (nextAction === "search" && !query.trim()) {
      setAction("search");
      setState("error");
      setError("Enter a search term to send the JSON POST request.");
      return;
    }

    activeRequest.current?.abort();
    const controller = new AbortController();
    activeRequest.current = controller;

    const path =
      nextAction === "list" ? "/documents" : "/documents/search";
    const url = `${mode === "proxy" ? "/api" : API_ORIGIN}${path}`;
    setAction(nextAction);
    setRequestUrl(url);
    setLastStatus(null);
    setError("");
    setState("loading");

    try {
      const response = await fetch(url, {
        method: nextAction === "list" ? "GET" : "POST",
        headers:
          nextAction === "search"
            ? { "Content-Type": "application/json" }
            : undefined,
        body:
          nextAction === "search"
            ? JSON.stringify({ query: query.trim() })
            : undefined,
        signal: controller.signal,
      });

      setLastStatus(response.status);
      if (!response.ok) {
        throw new Error(`The API returned HTTP ${response.status}.`);
      }

      const result = (await response.json()) as DocumentItem[];
      if (!controller.signal.aborted) {
        setItems(result);
        setState("success");
      }
    } catch (requestError) {
      if (controller.signal.aborted) return;

      setState("error");
      setError(
        requestError instanceof TypeError
          ? "The browser could not read the API response. Check the browser console for the CORS message; the API may have responded, but the browser withheld the response."
          : requestError instanceof Error
            ? requestError.message
            : "The request failed unexpectedly.",
      );
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null;
      }
    }
  }

  function chooseMode(nextMode: RequestMode) {
    activeRequest.current?.abort();
    activeRequest.current = null;
    setMode(nextMode);
    setState("idle");
    setError("");
    setLastStatus(null);
    setRequestUrl("");
  }

  const requestMethod = action === "list" ? "GET" : "POST";
  const requestPath =
    action === "list" ? "/documents" : "/documents/search";

  return (
    <main className="cors-page">
      <header className="cors-topbar">
        <a className="cors-brand" href="/" aria-label="Atlas Copilot home">
          <span className="cors-brand-mark">A</span>
          <span>Atlas Copilot</span>
        </a>
        <a className="cors-back-link" href="/">
          Back to chat
        </a>
      </header>

      <div className="cors-content">
        <section className="cors-intro">
          <p className="cors-eyebrow">DAY 8 · TRY IT 1</p>
          <h1>
            The browser meets
            <br />
            <span>the API.</span>
          </h1>
          <p className="cors-lede">
            Load Atlas documents two ways: through Vite’s same-origin proxy,
            then directly from the API with FastAPI CORS enabled.
          </p>
          <a className="cors-try2-link" href="/playground/day8-client">
            Continue to Try it 2: generate the typed client
            <span aria-hidden="true">→</span>
          </a>
        </section>

        <section className="cors-demo-card" aria-labelledby="cors-demo-title">
          <div className="cors-demo-heading">
            <div className="cors-api-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <rect x="3" y="4" width="18" height="6" rx="2" />
                <rect x="3" y="14" width="18" height="6" rx="2" />
                <path d="M7 7h.01M7 17h.01M11 7h7m-7 10h7" />
              </svg>
            </div>
            <div>
              <h2 id="cors-demo-title">Atlas documents</h2>
              <p>FastAPI · localhost:8000</p>
            </div>
            <span className="cors-live-badge">
              <span />
              API EXERCISE
            </span>
          </div>

          <div className="cors-mode-label">CHOOSE HOW THE BROWSER CONNECTS</div>
          <div className="cors-mode-picker" role="group" aria-label="Request mode">
            <button
              type="button"
              className={`cors-mode-button${mode === "direct" ? " selected" : ""}`}
              aria-pressed={mode === "direct"}
              onClick={() => chooseMode("direct")}
            >
              <span className="cors-mode-number">01</span>
              <span>
                <strong>Direct API</strong>
                <small>CORS must allow this page’s origin</small>
              </span>
              <code>localhost:8000</code>
            </button>
            <button
              type="button"
              className={`cors-mode-button${mode === "proxy" ? " selected" : ""}`}
              aria-pressed={mode === "proxy"}
              onClick={() => chooseMode("proxy")}
            >
              <span className="cors-mode-number">02</span>
              <span>
                <strong>Vite proxy</strong>
                <small>Same origin in development; no CORS needed</small>
              </span>
              <code>/api</code>
            </button>
          </div>

          <div className="cors-request-actions">
            <button
              className="cors-primary-button"
              type="button"
              disabled={state === "loading"}
              onClick={() => requestDocuments("list")}
            >
              {state === "loading" && action === "list" ? (
                <span className="cors-spinner" aria-hidden="true" />
              ) : null}
              List documents
            </button>
            <div className="cors-search-control">
              <label className="cors-sr-only" htmlFor="cors-search">
                Search documents
              </label>
              <input
                id="cors-search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    void requestDocuments("search");
                  }
                }}
                placeholder="e.g. billing"
                maxLength={200}
              />
              <button
                className="cors-search-button"
                type="button"
                disabled={state === "loading"}
                onClick={() => requestDocuments("search")}
              >
                {state === "loading" && action === "search" ? (
                  <span className="cors-spinner" aria-hidden="true" />
                ) : (
                  "Search (JSON POST)"
                )}
              </button>
            </div>
          </div>

          <div
            className={`cors-result cors-result-${state}`}
            aria-live="polite"
            aria-atomic="true"
            role={state === "error" ? "alert" : "status"}
          >
            {state === "idle" ? (
              <div className="cors-empty">
                <span className="cors-empty-mark" aria-hidden="true">
                  ↗
                </span>
                <span>
                  <strong>Ready to make a request</strong>
                  <small>
                    Try Direct API first to see the browser’s CORS protection.
                  </small>
                </span>
              </div>
            ) : null}
            {state === "loading" ? (
              <div className="cors-empty">
                <span className="cors-spinner cors-spinner-large" aria-hidden="true" />
                <span>
                  <strong>
                    {action === "list" ? "Loading documents…" : "Searching documents…"}
                  </strong>
                  <small>
                    {mode === "direct"
                      ? "Requesting the API from a different origin."
                      : "Vite forwards this same-origin request to FastAPI."}
                  </small>
                </span>
              </div>
            ) : null}
            {state === "error" ? (
              <div className="cors-error-content">
                <div className="cors-error-title">
                  <span className="cors-error-icon">!</span>
                  <strong>{lastStatus ? `HTTP ${lastStatus}` : "Request blocked"}</strong>
                </div>
                <p>{error}</p>
                {mode === "direct" ? (
                  <small>
                    For the proxy fix, select <strong>Vite proxy</strong> and try
                    again. For the CORS fix, allow the exact Vite origin using
                    the steps below, then retry Direct API.
                  </small>
                ) : null}
              </div>
            ) : null}
            {state === "success" ? (
              <div className="cors-documents">
                <div className="cors-success-summary">
                  <span className="cors-success-icon" aria-hidden="true">
                    ✓
                  </span>
                  <span>
                    <strong>
                      {items.length} {items.length === 1 ? "document" : "documents"}{" "}
                      returned
                    </strong>
                    <small>
                      {requestMethod} {requestUrl}
                    </small>
                  </span>
                  <span className="cors-http-status">200 OK</span>
                </div>
                {items.length > 0 ? (
                  <ul>
                    {items.map((document) => (
                      <li key={document.id}>
                        <span className="cors-doc-file" aria-hidden="true">
                          <svg viewBox="0 0 24 24">
                            <path d="M6 3.75h8l4 4V20a.75.75 0 0 1-.75.75h-11.5A.75.75 0 0 1 5 20V4.5a.75.75 0 0 1 1-.75Z" />
                            <path d="M14 4v4h4M8 13h8m-8 3h8" />
                          </svg>
                        </span>
                        <span className="cors-doc-copy">
                          <strong>{document.title}</strong>
                          <small>{document.summary}</small>
                        </span>
                        <span className="cors-doc-category">{document.category}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="cors-no-results">
                    No matching documents. Try another search term.
                  </p>
                )}
              </div>
            ) : null}
          </div>

          {requestUrl ? (
            <div className="cors-network-note">
              <span className="cors-network-dot" />
              Network request: <code>{requestMethod}</code>{" "}
              <code>{requestPath}</code>
              {action === "search" ? (
                <span className="cors-preflight-note">
                  · JSON content type triggers an <code>OPTIONS</code> preflight
                </span>
              ) : null}
            </div>
          ) : null}
        </section>

        <section className="cors-fix-grid" aria-label="CORS fixes">
          <article className="cors-fix-card">
            <div className="cors-fix-number">FIX A · DEVELOPMENT</div>
            <h2>Use the Vite proxy</h2>
            <p>
              The browser calls the frontend origin. Vite forwards <code>/api</code>{" "}
              to the backend and strips the prefix.
            </p>
            <pre>
              <code>{`server: {
  proxy: {
    "/api": {
      target: "http://localhost:8000",
      rewrite: (path) => path.replace(/^\\/api/, ""),
    },
  },
}`}</code>
            </pre>
            <span className="cors-fix-footnote">
              Already configured in <code>frontend/vite.config.js</code>
            </span>
          </article>

          <article className="cors-fix-card">
            <div className="cors-fix-number">FIX B · FASTAPI</div>
            <h2>Allow the frontend origin</h2>
            <p>
              Set the exact browser origin, restart the API, then test Direct API.
              Scheme, host, and port must all match.
            </p>
            <pre>
              <code>{`$env:ATLAS_CORS_ORIGINS = "http://localhost:5173"
uv run uvicorn backend.playground.documents_api:app --reload --port 8000`}</code>
            </pre>
            <span className="cors-fix-footnote">
              For another Vite port or host, use that origin instead.
            </span>
          </article>
        </section>

        <section className="cors-steps" aria-label="Exercise steps">
          <span className="cors-steps-heading">TRY IT 1 · THE REQUEST PATH</span>
          <ol>
            <li>
              <span>1</span>
              <p>
                <strong>Observe the browser block</strong>
                <small>Start the API without ATLAS_CORS_ORIGINS and try Direct API.</small>
              </p>
            </li>
            <li>
              <span>2</span>
              <p>
                <strong>Fix it with the proxy</strong>
                <small>Switch to Vite proxy and list documents, then search.</small>
              </p>
            </li>
            <li>
              <span>3</span>
              <p>
                <strong>Fix direct access with CORS</strong>
                <small>
                  Set the exact origin above and restart; search and inspect OPTIONS
                  in DevTools → Network.
                </small>
              </p>
            </li>
          </ol>
        </section>

        <p className="cors-footer">
          <span>Atlas Copilot</span>
          <span>·</span>
          Day 8 · Full-stack integration
        </p>
      </div>
    </main>
  );
}
