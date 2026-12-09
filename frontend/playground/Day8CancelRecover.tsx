import { Component, Suspense, useState, type FormEvent, type ReactNode } from "react";
import {
  QueryErrorResetBoundary,
  useQueryClient,
  useSuspenseQuery,
} from "@tanstack/react-query";
import { ApiError, getDocument, type DocumentOut } from "./api";
import "./Day8CancelRecover.css";

const SAMPLE_IDS = ["account-access", "billing-basics"];
const documentKey = (id: string) => ["document-detail", id] as const;

type PanelErrorBoundaryProps = {
  children: ReactNode;
  onReset: () => void;
};

type PanelErrorBoundaryState = {
  error: Error | null;
};

class PanelErrorBoundary extends Component<
  PanelErrorBoundaryProps,
  PanelErrorBoundaryState
> {
  state: PanelErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): PanelErrorBoundaryState {
    return { error };
  }

  render() {
    if (this.state.error) {
      const error = this.state.error;
      const message =
        error instanceof ApiError
          ? error.message
          : error.message || "The document request failed.";

      return (
        <div className="cancel-error" role="alert">
          <span className="cancel-error-mark" aria-hidden="true">!</span>
          <div>
            <strong>Couldn’t load this document</strong>
            <p>{message}</p>
            <button
              type="button"
              onClick={() => {
                this.props.onReset();
                this.setState({ error: null });
              }}
            >
              Retry request
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

function DocumentPanel({ id }: { id: string }) {
  const { data } = useSuspenseQuery({
    queryKey: documentKey(id),
    queryFn: ({ signal }) =>
      getDocument(id, AbortSignal.any([signal, AbortSignal.timeout(3000)])),
  });

  return <DocumentDetails document={data} />;
}

function DocumentDetails({ document }: { document: DocumentOut }) {
  return (
    <dl className="cancel-document-details">
      <div>
        <dt>Title</dt>
        <dd>{document.title}</dd>
      </div>
      <div>
        <dt>Category</dt>
        <dd>{document.category}</dd>
      </div>
      <div>
        <dt>Summary</dt>
        <dd>{document.summary}</dd>
      </div>
      <div>
        <dt>Document ID</dt>
        <dd><code>{document.id}</code></dd>
      </div>
    </dl>
  );
}

function LoadingPanel() {
  return (
    <div className="cancel-loading" role="status">
      <span className="cancel-spinner" />
      Loading document…
    </div>
  );
}

export default function Day8CancelRecover() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState("account-access");
  const [idInput, setIdInput] = useState("account-access");

  function selectDocument(id: string) {
    if (!id.trim() || id === selectedId) return;
    void queryClient.cancelQueries({ queryKey: documentKey(selectedId) });
    setSelectedId(id);
    setIdInput(id);
  }

  function submitId(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    selectDocument(idInput.trim());
  }

  return (
    <main className="cancel-page">
      <header className="cancel-topbar">
        <a className="cancel-brand" href="/" aria-label="Atlas Copilot home">
          <span className="cancel-brand-mark">A</span>
          <span>Atlas Copilot</span>
        </a>
        <nav aria-label="Day 8 exercises">
          <a href="/playground/day8-cors">Try it 1 · CORS</a>
          <a href="/playground/day8-client">Try it 2 · Client</a>
          <a href="/playground/day8-cache">Try it 3 · Cache</a>
        </nav>
      </header>

      <div className="cancel-content">
        <section className="cancel-intro">
          <p className="cancel-eyebrow">DAY 8 · TRY IT 4</p>
          <h1>
            Cancel fast.
            <br />
            <span>Recover cleanly.</span>
          </h1>
          <p>
            Load a document by ID with request cancellation, a 3-second timeout,
            Suspense, and a panel-level error boundary.
          </p>
        </section>

        <section className="cancel-card" aria-labelledby="cancel-card-title">
          <div className="cancel-card-heading">
            <div className="cancel-api-icon" aria-hidden="true">↗</div>
            <div>
              <h2 id="cancel-card-title">Document detail panel</h2>
              <p>useSuspenseQuery · AbortSignal · ErrorBoundary</p>
            </div>
          </div>

          <div className="cancel-controls">
            <span className="cancel-control-label">Switch IDs quickly</span>
            <div className="cancel-sample-buttons">
              {SAMPLE_IDS.map((id) => (
                <button
                  key={id}
                  type="button"
                  className={selectedId === id ? "selected" : ""}
                  aria-pressed={selectedId === id}
                  onClick={() => selectDocument(id)}
                >
                  {id}
                </button>
              ))}
            </div>
            <form onSubmit={submitId}>
              <label htmlFor="cancel-document-id">Or load a document ID</label>
              <input
                id="cancel-document-id"
                value={idInput}
                onChange={(event) => setIdInput(event.target.value)}
                placeholder="e.g. returns-policy"
              />
              <button type="submit" disabled={!idInput.trim()}>Load ID</button>
            </form>
          </div>

          <div className="cancel-panel" aria-live="polite">
            <div className="cancel-panel-heading">
              <span>GET /documents/{selectedId}</span>
              <span>timeout · 3s</span>
            </div>
            <QueryErrorResetBoundary>
              {({ reset }) => (
                <PanelErrorBoundary key={selectedId} onReset={reset}>
                  <Suspense fallback={<LoadingPanel />}>
                    <DocumentPanel id={selectedId} />
                  </Suspense>
                </PanelErrorBoundary>
              )}
            </QueryErrorResetBoundary>
          </div>

          <div className="cancel-notes">
            <div>
              <strong>Cancel</strong>
              <p>Change IDs while loading. The previous request is aborted; verify “(canceled)” in Network.</p>
            </div>
            <div>
              <strong>Timeout</strong>
              <p>Each request combines query cancellation with <code>AbortSignal.timeout(3000)</code>.</p>
            </div>
            <div>
              <strong>Recover</strong>
              <p>Stop the API, observe the panel error, restart it, then use Retry without reloading the page.</p>
            </div>
          </div>

          <p className="cancel-boundary-note">
            Error boundaries catch errors thrown while rendering. Errors thrown
            directly inside an event handler aren’t caught by them; this panel
            uses a query so request errors surface through render and Retry can
            reset the query boundary.
          </p>
        </section>
        <p className="cancel-footer">Atlas Copilot <span>·</span> Day 8 · Cancellation &amp; recovery</p>
      </div>
    </main>
  );
}
