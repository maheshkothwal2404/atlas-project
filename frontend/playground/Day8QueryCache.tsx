import { useState, type FormEvent } from "react";
import { ApiError, type DocumentIn } from "./api";
import {
  useCreateDocument,
  useDeleteDocument,
  useDocumentSearch,
  useDocuments,
} from "./useDocuments";
import "./Day8QueryCache.css";

const INITIAL_DRAFT: DocumentIn = {
  title: "",
  category: "",
  summary: "",
};

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.kind === "validation") return `Validation error: ${error.message}`;
    if (error.kind === "network") return "API unavailable. Check that FastAPI is running.";
    return error.message;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}

export default function Day8QueryCache() {
  const documentsQuery = useDocuments();
  const [searchInput, setSearchInput] = useState("");
  const [submittedSearch, setSubmittedSearch] = useState("");
  const searchQuery = useDocumentSearch(submittedSearch);
  const createMutation = useCreateDocument();
  const deleteMutation = useDeleteDocument();
  const [draft, setDraft] = useState(INITIAL_DRAFT);
  const [notice, setNotice] = useState("");
  const activeQuery = submittedSearch ? searchQuery : documentsQuery;
  const displayedDocuments = activeQuery.data;

  function updateDraft(field: keyof DocumentIn, value: string) {
    setDraft((current) => ({ ...current, [field]: value }));
    setNotice("");
  }

  function submitDocument(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = {
      title: draft.title.trim(),
      category: draft.category.trim(),
      summary: draft.summary.trim(),
    };

    createMutation.mutate(input, {
      onSuccess: (document) => {
        setDraft(INITIAL_DRAFT);
        setNotice(`“${document.title}” added. The documents query was invalidated and refreshed.`);
      },
    });
  }

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmittedSearch(searchInput.trim());
  }

  function refreshDocumentList() {
    setSearchInput("");
    setSubmittedSearch("");
    void documentsQuery.refetch();
  }

  function removeDocument(id: string, title: string) {
    deleteMutation.mutate(id, {
      onSuccess: (document) => {
        setNotice(`“${document.title}” was deleted.`);
      },
    });
  }

  const isFresh = activeQuery.isSuccess && !activeQuery.isStale;

  return (
    <main className="cache-page">
      <header className="cache-topbar">
        <a className="cache-brand" href="/" aria-label="Atlas Copilot home">
          <span className="cache-brand-mark">A</span>
          <span>Atlas Copilot</span>
        </a>
        <a className="cache-back-link" href="/playground/day8-client">
          Back to Try it 2
        </a>
        <a className="cache-back-link" href="/playground/day8-cancel">
          Try it 4 · Cancel &amp; recover
        </a>
      </header>

      <div className="cache-content">
        <section className="cache-intro">
          <p className="cache-eyebrow">DAY 8 · TRY IT 3</p>
          <h1>
            Fresh data,
            <br />
            <span>without the busywork.</span>
          </h1>
          <p>
            TanStack Query caches the document list, keeps it fresh on focus,
            and refreshes it after a successful create.
          </p>
        </section>

        <section className="cache-card" aria-labelledby="cache-card-title">
          <div className="cache-card-heading">
            <div className="cache-api-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M4 7h16M4 12h16M4 17h16" />
                <circle cx="8" cy="7" r="1.5" />
                <circle cx="15" cy="12" r="1.5" />
                <circle cx="10" cy="17" r="1.5" />
              </svg>
            </div>
            <div>
              <h2 id="cache-card-title">Knowledge documents</h2>
              <p>useQuery · useMutation · targeted invalidation</p>
            </div>
            <span className={`cache-status-badge${isFresh ? " fresh" : ""}`}>
              <span />
              {activeQuery.isFetching ? "SYNCING" : isFresh ? "FRESH · 30s" : "STALE"}
            </span>
          </div>

          <div className="cache-list-toolbar">
            <div>
              <strong>Document library</strong>
              <span>
                {displayedDocuments
                  ? submittedSearch
                    ? `${displayedDocuments.length} matches · POST /documents/search`
                    : `${displayedDocuments.length} items · GET /documents?limit=20`
                  : submittedSearch
                    ? "POST /documents/search"
                    : "GET /documents?limit=20"}
              </span>
            </div>
            <button
              className="cache-refresh-button"
              type="button"
              disabled={activeQuery.isFetching || documentsQuery.isFetching}
              onClick={refreshDocumentList}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M20 7v5h-5M4 17v-5h5" />
                <path d="M5.6 9a7 7 0 0 1 11.6-2L20 12M4 12l2.8 5a7 7 0 0 0 11.6-2" />
              </svg>
              Refresh
            </button>
          </div>

          <form className="cache-search-form" onSubmit={submitSearch}>
            <label className="cache-search-label" htmlFor="document-search">
              Search documents
            </label>
            <input
              id="document-search"
              type="search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search by title, category, or summary"
            />
            <button type="submit" disabled={!searchInput.trim() || searchQuery.isFetching}>
              {searchQuery.isFetching ? "Searching…" : "Search"}
            </button>
            {submittedSearch ? (
              <button
                className="cache-search-clear"
                type="button"
                onClick={() => {
                  setSearchInput("");
                  setSubmittedSearch("");
                }}
              >
                Clear
              </button>
            ) : null}
          </form>

          <div
            className="cache-documents"
            aria-live="polite"
            aria-busy={activeQuery.isFetching}
          >
            {activeQuery.isPending ? (
              <div className="cache-message" role="status">
                <span className="cache-spinner" />
                {submittedSearch ? "Searching documents…" : "Loading documents…"}
              </div>
            ) : null}
            {activeQuery.isError ? (
              <div className="cache-error" role="alert">
                <strong>
                  {submittedSearch ? "Couldn’t search documents" : "Couldn’t load the document list"}
                </strong>
                <span>{getErrorMessage(activeQuery.error)}</span>
                <button
                  type="button"
                  onClick={() => void activeQuery.refetch()}
                  disabled={activeQuery.isFetching}
                >
                  Retry request
                </button>
                <small>
                  Automatic retries skip 4xx client errors. Network and 5xx
                  failures retry up to two times.
                </small>
              </div>
            ) : null}
            {deleteMutation.isError ? (
              <div className="cache-error" role="alert">
                <strong>Couldn’t delete the document</strong>
                <span>{getErrorMessage(deleteMutation.error)}</span>
              </div>
            ) : null}
            {displayedDocuments ? (
              displayedDocuments.length ? (
                <ul className="cache-document-list">
                  {displayedDocuments.map((document) => (
                    <li key={document.id}>
                      <span className="cache-file-icon" aria-hidden="true">
                        <svg viewBox="0 0 24 24">
                          <path d="M6 3.75h8l4 4V20a.75.75 0 0 1-.75.75h-11.5A.75.75 0 0 1 5 20V4.5a.75.75 0 0 1 1-.75Z" />
                          <path d="M14 4v4h4M8 13h8m-8 3h8" />
                        </svg>
                      </span>
                      <span className="cache-doc-copy">
                        <strong>{document.title}</strong>
                        <small>{document.summary}</small>
                      </span>
                      <span className="cache-category">{document.category}</span>
                      <button
                        className="cache-delete-button"
                        type="button"
                        aria-label={`Delete ${document.title}`}
                        title={`Delete ${document.title}`}
                        disabled={deleteMutation.isPending}
                        onClick={() => removeDocument(document.id, document.title)}
                      >
                        <svg viewBox="0 0 24 24" aria-hidden="true">
                          <path d="M4 7h16M9 7V4h6v3m3 0-.8 13H6.8L6 7m4 4v5m4-5v5" />
                        </svg>
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="cache-message">
                  {submittedSearch
                    ? `No documents found for “${submittedSearch}”.`
                    : "No documents yet. Add one using the form below."}
                </div>
              )
            ) : null}
          </div>

          <form className="cache-create-form" onSubmit={submitDocument}>
            <div className="cache-form-heading">
              <span className="cache-form-number">MUTATION</span>
              <span>ADD A DOCUMENT</span>
              <span className="cache-post-label">POST /documents</span>
            </div>
            <div className="cache-form-grid">
              <label>
                Title
                <input
                  required
                  minLength={3}
                  maxLength={120}
                  value={draft.title}
                  onChange={(event) => updateDraft("title", event.target.value)}
                  placeholder="e.g. Returns and refunds"
                />
              </label>
              <label>
                Category
                <input
                  required
                  minLength={2}
                  maxLength={50}
                  value={draft.category}
                  onChange={(event) => updateDraft("category", event.target.value)}
                  placeholder="e.g. Orders"
                />
              </label>
              <label className="cache-summary-field">
                Summary
                <input
                  required
                  minLength={5}
                  maxLength={300}
                  value={draft.summary}
                  onChange={(event) => updateDraft("summary", event.target.value)}
                  placeholder="A short description of this support document"
                />
              </label>
            </div>
            {createMutation.isError ? (
              <p className="cache-mutation-error" role="alert">
                {getErrorMessage(createMutation.error)}
              </p>
            ) : null}
            {notice ? (
              <p className="cache-mutation-success" role="status">
                {notice}
              </p>
            ) : null}
            <div className="cache-form-footer">
              <span>
                Success seeds the detail cache and invalidates{" "}
                <code>["documents"]</code>.
              </span>
              <button
                className="cache-add-button"
                type="submit"
                disabled={createMutation.isPending}
              >
                {createMutation.isPending ? (
                  <>
                    <span className="cache-button-spinner" />
                    Adding…
                  </>
                ) : (
                  <>
                    <span aria-hidden="true">+</span>
                    Add document
                  </>
                )}
              </button>
            </div>
          </form>

          <div className="cache-behavior-note">
            <span className="cache-note-icon">i</span>
            <p>
              <strong>Try it:</strong> Load the list, switch tabs away and back
              within 30 seconds, then add a document. Watch the Network panel:
              no focus refetch while fresh; mutation invalidation fetches the
              updated list without a page reload.
            </p>
          </div>
        </section>

        <section className="cache-steps" aria-label="Cache exercise details">
          <div>
            <span>01</span>
            <p>
              <strong>Cache</strong>
              <small>
                <code>staleTime: 30_000</code> prevents a focus refetch while fresh.
              </small>
            </p>
          </div>
          <div>
            <span>02</span>
            <p>
              <strong>Invalidate</strong>
              <small>
                <code>onSuccess</code> invalidates the <code>documents</code> key prefix.
              </small>
            </p>
          </div>
          <div>
            <span>03</span>
            <p>
              <strong>Retry selectively</strong>
              <small>4xx errors never retry; network and 5xx retry up to twice.</small>
            </p>
          </div>
        </section>

        <p className="cache-footer">
          Atlas Copilot <span>·</span> Day 8 · Server state
        </p>
      </div>
    </main>
  );
}
