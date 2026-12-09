import { useState } from "react";
import {
  ApiError,
  getDocument,
  listDocuments,
  type ApiErrorKind,
  type DocumentOut,
} from "./api";
import "./Day8TypedClient.css";

type RequestState =
  | { status: "idle" }
  | { status: "loading"; label: string }
  | { status: "success"; label: string; documents: DocumentOut[] }
  | {
      status: "error";
      label: string;
      kind: ApiErrorKind;
      message: string;
      statusCode?: number;
    };

const ERROR_DETAILS: Record<ApiErrorKind, { title: string; explanation: string }> = {
  not_found: {
    title: "Not found",
    explanation: "The route exists, but the requested document ID does not.",
  },
  validation: {
    title: "Validation error",
    explanation: "The request reached the API, but its query parameters were invalid.",
  },
  timeout: {
    title: "Request timed out",
    explanation: "The request exceeded its configured timeout.",
  },
  network: {
    title: "Network error",
    explanation: "The API could not be reached. Stop it and try again to reproduce this.",
  },
  server: {
    title: "Server error",
    explanation: "The API responded with a 5xx status.",
  },
  http: {
    title: "HTTP error",
    explanation: "The API returned an unsuccessful HTTP response.",
  },
};

function getErrorDetails(error: unknown): {
  kind: ApiErrorKind;
  message: string;
  statusCode?: number;
} {
  if (error instanceof ApiError) {
    return {
      kind: error.kind,
      message: error.message,
      statusCode: error.status,
    };
  }

  return {
    kind: "http",
    message: error instanceof Error ? error.message : "An unexpected error occurred.",
  };
}

export default function Day8TypedClient() {
  const [state, setState] = useState<RequestState>({ status: "idle" });

  async function runRequest(
    label: string,
    request: () => Promise<DocumentOut | DocumentOut[]>,
  ) {
    setState({ status: "loading", label });

    try {
      const result = await request();
      setState({
        status: "success",
        label,
        documents: Array.isArray(result) ? result : [result],
      });
    } catch (error) {
      const details = getErrorDetails(error);
      setState({
        status: "error",
        label,
        ...details,
      });
    }
  }

  const requestLabel = state.status === "idle" ? "" : state.label;

  return (
    <main className="typed-page">
      <header className="typed-topbar">
        <a className="typed-brand" href="/" aria-label="Atlas Copilot home">
          <span className="typed-brand-mark">A</span>
          <span>Atlas Copilot</span>
        </a>
        <a className="typed-back-link" href="/playground/day8-cors">
          Day 8 · CORS exercise
        </a>
        <a className="typed-back-link" href="/playground/day8-cache">
          Try it 3 · Cache
        </a>
      </header>

      <div className="typed-content">
        <section className="typed-intro">
          <p className="typed-eyebrow">DAY 8 · TRY IT 2</p>
          <h1>
            Let the API
            <br />
            <span>define the types.</span>
          </h1>
          <p>
            Generate TypeScript from FastAPI’s OpenAPI schema. This client checks
            paths, parameters, and responses at build time.
          </p>
        </section>

        <section className="typed-card" aria-labelledby="typed-card-title">
          <div className="typed-card-heading">
            <div className="typed-api-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M7 3.75h7l4 4V20a.75.75 0 0 1-.75.75h-10.5A.75.75 0 0 1 6 20V4.5a.75.75 0 0 1 1-.75Z" />
                <path d="M14 4v4h4M9 13l-2 2 2 2m6-4 2 2-2 2m-2-5-2 6" />
              </svg>
            </div>
            <div>
              <h2 id="typed-card-title">Generated API client</h2>
              <p>openapi-fetch · OpenAPI types · API_URL = /api</p>
            </div>
            <span className="typed-badge">TYPE-SAFE</span>
          </div>

          <div className="typed-controls">
            <button
              className="typed-primary-button"
              type="button"
              disabled={state.status === "loading"}
              onClick={() =>
                void runRequest("GET /documents?limit=20", () => listDocuments(20))
              }
            >
              List documents
            </button>
            <button
              className="typed-secondary-button"
              type="button"
              disabled={state.status === "loading"}
              onClick={() =>
                void runRequest("GET /documents/missing-id", () =>
                  getDocument("missing-id"),
                )
              }
            >
              Request missing ID · 404
            </button>
            <button
              className="typed-secondary-button"
              type="button"
              disabled={state.status === "loading"}
              onClick={() =>
                void runRequest("GET /documents?limit=0", () => listDocuments(0))
              }
            >
              Invalid limit · 422
            </button>
          </div>

          <div className="typed-stop-note">
            <span className="typed-stop-dot" />
            <span>
              To test a stopped API, stop Uvicorn and click <strong>List documents</strong>.
              The client classifies the connection failure as <code>network</code>.
            </span>
          </div>

          <div
            className={`typed-result typed-result-${state.status}`}
            aria-live="polite"
            aria-atomic="true"
            role={state.status === "error" ? "alert" : "status"}
          >
            {state.status === "idle" ? (
              <div className="typed-placeholder">
                <span className="typed-placeholder-icon" aria-hidden="true">
                  {"</>"}
                </span>
                <span>
                  <strong>Make a typed request</strong>
                  <small>Select a request above to inspect its response.</small>
                </span>
              </div>
            ) : null}
            {state.status === "loading" ? (
              <div className="typed-placeholder">
                <span className="typed-spinner" aria-hidden="true" />
                <span>
                  <strong>Request in progress</strong>
                  <small>{state.label}</small>
                </span>
              </div>
            ) : null}
            {state.status === "error" ? (
              <div className="typed-error">
                <div className="typed-error-heading">
                  <span className="typed-error-mark">!</span>
                  <span>
                    <strong>{ERROR_DETAILS[state.kind].title}</strong>
                    <small>
                      {state.statusCode
                        ? `HTTP ${state.statusCode} · ${state.label}`
                        : state.label}
                    </small>
                  </span>
                  <code className="typed-error-kind">{state.kind}</code>
                </div>
                <p>{state.message}</p>
                <small className="typed-error-explanation">
                  {ERROR_DETAILS[state.kind].explanation}
                </small>
              </div>
            ) : null}
            {state.status === "success" ? (
              <div className="typed-success">
                <div className="typed-success-heading">
                  <span className="typed-success-mark">✓</span>
                  <span>
                    <strong>
                      {state.documents.length}{" "}
                      {state.documents.length === 1 ? "document" : "documents"} returned
                    </strong>
                    <small>{state.label}</small>
                  </span>
                  <code>200 OK</code>
                </div>
                <ul>
                  {state.documents.map((document) => (
                    <li key={document.id}>
                      <strong>{document.title}</strong>
                      <span>{document.summary}</span>
                      <small>{document.category}</small>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>

          <div className="typed-code">
            <div className="typed-code-heading">
              <span>THE SHARED call() WRAPPER</span>
              <span>src/api/client.ts</span>
            </div>
            <pre>
              <code>{`const { data, error, response } = await api.GET(
  "/documents/{doc_id}",
  { params: { path: { doc_id: "kb-42" } } },
);

if (error) throw toApiError(response.status, error);
return data; // DocumentOut, generated from OpenAPI`}</code>
            </pre>
          </div>

          <p className="typed-compile-note">
            Compile-time check: <code>api.GET("/documnets")</code> is marked as a
            TypeScript error in <code>playground/api.ts</code>.
          </p>
        </section>

        <section className="typed-steps">
          <span className="typed-steps-heading">TRY IT 2 · ERROR CONTRACT</span>
          <div className="typed-step-grid">
            <article>
              <span>01</span>
              <p>
                <strong>Generate</strong>
                <small>
                  Run <code>npm run gen:api</code> while the API is running.
                </small>
              </p>
            </article>
            <article>
              <span>02</span>
              <p>
                <strong>Inspect API error kinds</strong>
                <small>Compare the missing ID, invalid limit, and stopped API.</small>
              </p>
            </article>
            <article>
              <span>03</span>
              <p>
                <strong>Check the types</strong>
                <small>Change a path or response field and run typecheck.</small>
              </p>
            </article>
          </div>
        </section>

        <p className="typed-footer">
          Atlas Copilot <span>·</span> Day 8 · Typed API client
        </p>
      </div>
    </main>
  );
}
