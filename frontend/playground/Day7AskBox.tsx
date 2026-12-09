import { useEffect, useRef, useState, type FormEvent } from "react";

const DOCUMENTS = {
  "account-access": {
    title: "Getting back into your account",
    category: "ACCOUNT ACCESS",
    body: "If you cannot sign in, first check that you are using the email address linked to your account. You can request a password reset from the sign-in screen; the reset link expires after 30 minutes.",
    updated: "Updated today",
  },
  "billing-basics": {
    title: "Understanding your latest invoice",
    category: "BILLING",
    body: "Your invoice lists the plan, billing period, and payment method on file. If a charge looks unfamiliar, compare its date with your renewal date before contacting the support team.",
    updated: "Updated yesterday",
  },
} as const;

type DocumentId = keyof typeof DOCUMENTS;
type SupportDocument = (typeof DOCUMENTS)[DocumentId];
type DocumentLoadState =
  | { status: "loading"; id: DocumentId }
  | { status: "loaded"; id: DocumentId; document: SupportDocument }
  | { status: "error"; id: DocumentId; message: string };

type AskState =
  | { status: "idle" }
  | { status: "sending" }
  | { status: "error"; message: string }
  | { status: "done"; answer: string };

function fakeSend(question: string): Promise<string> {
  return new Promise((resolve, reject) => {
    window.setTimeout(() => {
      if (Math.random() < 1 / 3) {
        reject(new Error("The demo request failed. Your draft is still here."));
        return;
      }

      resolve(
        `A good first step for "${question}" is to break it into one small, testable action.`,
      );
    }, 800);
  });
}

function validateQuestion(question: string): string | null {
  const length = question.trim().length;

  if (length === 0) return "Write a question before you send it.";
  if (length < 3) return "Use at least 3 non-blank characters.";
  if (length > 500) return "Keep your question under 500 characters.";

  return null;
}

function fakeLoad(
  id: DocumentId,
  signal: AbortSignal,
): Promise<SupportDocument> {
  return new Promise((resolve, reject) => {
    const handleAbort = () => {
      window.clearTimeout(timeoutId);
      reject(new DOMException("Document load cancelled.", "AbortError"));
    };

    const timeoutId = window.setTimeout(() => {
      signal.removeEventListener("abort", handleAbort);
      resolve(DOCUMENTS[id]);
    }, Math.random() * 1000);

    if (signal.aborted) {
      handleAbort();
      return;
    }

    signal.addEventListener("abort", handleAbort, { once: true });
  });
}

export default function Day7AskBox() {
  const [draft, setDraft] = useState("");
  const [askState, setAskState] = useState<AskState>({ status: "idle" });
  const [hasAttemptedSubmit, setHasAttemptedSubmit] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [selectedDocumentId, setSelectedDocumentId] =
    useState<DocumentId>("account-access");
  const [documentState, setDocumentState] = useState<DocumentLoadState>({
    status: "loading",
    id: "account-access",
  });
  const sendingRef = useRef(false);

  const validationError = validateQuestion(draft);
  const showValidationError =
    validationError !== null &&
    (hasAttemptedSubmit || draft.trim().length > 0);
  const isSending = askState.status === "sending";

  useEffect(() => {
    if (!isSending) return;

    const startedAt = Date.now();
    console.info("[Day 7 Try it 3] send timer started");
    const intervalId = window.setInterval(() => {
      setElapsedSeconds((Date.now() - startedAt) / 1000);
    }, 100);

    return () => {
      window.clearInterval(intervalId);
      console.info("[Day 7 Try it 3] send timer cleaned up");
    };
  }, [isSending]);

  useEffect(() => {
    const controller = new AbortController();
    console.info(`[Day 7 Try it 3] loading document: ${selectedDocumentId}`);
    setDocumentState({ status: "loading", id: selectedDocumentId });

    fakeLoad(selectedDocumentId, controller.signal)
      .then((document) => {
        if (!controller.signal.aborted) {
          setDocumentState({
            status: "loaded",
            id: selectedDocumentId,
            document,
          });
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;

        setDocumentState({
          status: "error",
          id: selectedDocumentId,
          message:
            error instanceof Error ? error.message : "Could not load document.",
        });
      });

    return () => {
      console.info(
        `[Day 7 Try it 3] cancelling document load: ${selectedDocumentId}`,
      );
      controller.abort();
    };
  }, [selectedDocumentId]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setHasAttemptedSubmit(true);

    if (sendingRef.current || validationError) return;

    sendingRef.current = true;
    setElapsedSeconds(0);
    setAskState({ status: "sending" });

    try {
      const answer = await fakeSend(draft.trim());
      setAskState({ status: "done", answer });
      setDraft("");
      setHasAttemptedSubmit(false);
    } catch (error) {
      setAskState({
        status: "error",
        message:
          error instanceof Error ? error.message : "Something went wrong.",
      });
    } finally {
      sendingRef.current = false;
    }
  }

  function handleDraftChange(value: string) {
    setDraft(value);
    setHasAttemptedSubmit(false);
    if (!isSending) setAskState({ status: "idle" });
  }

  function renderAskState() {
    switch (askState.status) {
      case "idle":
        return (
          <>
            <span className="day7-state-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M12 8v4l2.5 2.5M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
              </svg>
            </span>
            <span>
              <strong>Ready when you are</strong>
              <span className="day7-state-detail">
                Your question stays in this browser.
              </span>
            </span>
          </>
        );
      case "sending":
        return (
          <>
            <span className="day7-spinner" aria-hidden="true" />
            <span>
              <strong>Sending your question</strong>
              <span className="day7-state-detail">
                The demo takes about 800 ms. Elapsed:{" "}
                {elapsedSeconds.toFixed(1)}s
              </span>
            </span>
          </>
        );
      case "error":
        return (
          <>
            <span className="day7-state-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M12 9v4m0 4h.01M10.3 3.9 2.8 17a2 2 0 0 0 1.7 3h15a2 2 0 0 0 1.7-3l-7.5-13.1a2 2 0 0 0-3.4 0Z" />
              </svg>
            </span>
            <span>
              <strong>Couldn’t send that yet</strong>
              <span className="day7-state-detail">{askState.message}</span>
            </span>
          </>
        );
      case "done":
        return (
          <>
            <span className="day7-state-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="m5 12 4 4L19 6" />
              </svg>
            </span>
            <span>
              <strong>Answer ready</strong>
              <span className="day7-state-detail">{askState.answer}</span>
            </span>
          </>
        );
    }
  }

  return (
    <main className="day7-page">
      <style>{styles}</style>
      <header className="day7-topbar">
        <a className="day7-brand" href="/" aria-label="Atlas Copilot home">
          <span className="day7-brand-mark" aria-hidden="true">
            A
          </span>
          <span>Atlas Copilot</span>
        </a>
        <span className="day7-session">
          <span className="day7-session-dot" />
          Playground / Day 7
        </span>
      </header>

      <div className="day7-content">
        <section className="day7-intro" aria-labelledby="day7-title">
          <p className="day7-eyebrow">STATE · EFFECTS · FORMS · CUSTOM HOOKS</p>
          <h1 id="day7-title">
            Ask a question.
            <br />
            <span>See state in action.</span>
          </h1>
          <p className="day7-lede">
            A tiny support assistant to explore state-driven UI, controlled
            inputs, validation, async feedback, and effect cleanup.
          </p>
          <div className="day7-exercise-tags" aria-label="Exercises included">
            <span>Try it 1 · State model</span>
            <span>Try it 2 · Controlled form</span>
            <span>Try it 3 · Effects &amp; cleanup</span>
          </div>
        </section>

        <section className="day7-card" aria-label="Ask the support assistant">
          <div className="day7-card-heading">
            <div className="day7-assistant-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M20 11.5a7.5 7.5 0 0 1-8 7.5 8.6 8.6 0 0 1-3.6-.8L4 20l1.2-3.3A7.2 7.2 0 0 1 4 12c0-4.1 3.6-7.5 8-7.5s8 3.1 8 7Z" />
                <path d="M8 12h.01M12 12h.01M16 12h.01" />
              </svg>
            </div>
            <div>
              <h2>Ask Atlas</h2>
              <p>What would you like a hand with?</p>
            </div>
            <span className="day7-demo-badge">DEMO</span>
          </div>

          <form className="day7-form" onSubmit={handleSubmit} noValidate>
            <label htmlFor="day7-question">Your question</label>
            <textarea
              id="day7-question"
              name="question"
              value={draft}
              onChange={(event) => handleDraftChange(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              placeholder="e.g. How do I reset my account password?"
              maxLength={500}
              rows={4}
              disabled={isSending}
              aria-invalid={showValidationError}
              aria-describedby={
                showValidationError
                  ? "day7-question-error day7-question-hint"
                  : "day7-question-hint"
              }
            />
            <div className="day7-field-meta">
              {showValidationError ? (
                <span className="day7-validation" id="day7-question-error">
                  {validationError}
                </span>
              ) : (
                <span />
              )}
              <span className="day7-count">{draft.length}/500</span>
            </div>
            <p className="day7-hint" id="day7-question-hint">
              3–500 characters · Enter to send · Shift+Enter for a new line
            </p>
            <button
              className="day7-submit"
              type="submit"
              disabled={isSending}
            >
              {isSending ? (
                <>
                  Sending
                  <span className="day7-button-spinner" aria-hidden="true" />
                </>
              ) : (
                <>
                  Send question
                  <svg viewBox="0 0 20 20" aria-hidden="true">
                    <path d="M3 10h13m-5-5 5 5-5 5" />
                  </svg>
                </>
              )}
            </button>
          </form>

          <div
            className={`day7-state-panel day7-state-${askState.status}`}
            aria-live="polite"
            aria-atomic="true"
            role={askState.status === "error" ? "alert" : "status"}
          >
            {renderAskState()}
          </div>
        </section>

        <section
          className="day7-document-card"
          aria-labelledby="day7-documents-title"
        >
          <div className="day7-document-heading">
            <div>
              <p className="day7-document-eyebrow">TRY IT 3 · EFFECTS &amp; CLEANUP</p>
              <h2 id="day7-documents-title">Load a help document</h2>
              <p>Switch documents quickly to see the previous request cancel.</p>
            </div>
            <span className="day7-doc-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M6 3.75h8l4 4V20a.75.75 0 0 1-.75.75h-11.5A.75.75 0 0 1 5 20V4.5a.75.75 0 0 1 1-.75Z" />
                <path d="M14 4v4h4M8 13h8M8 16h8" />
              </svg>
            </span>
          </div>

          <div className="day7-document-tabs" aria-label="Choose a document">
            <button
              type="button"
              className="day7-document-tab"
              aria-pressed={selectedDocumentId === "account-access"}
              onClick={() => setSelectedDocumentId("account-access")}
            >
              Account access
            </button>
            <button
              type="button"
              className="day7-document-tab"
              aria-pressed={selectedDocumentId === "billing-basics"}
              onClick={() => setSelectedDocumentId("billing-basics")}
            >
              Billing basics
            </button>
          </div>

          {documentState.status === "loaded" &&
          documentState.id === selectedDocumentId ? (
            <article className="day7-document-body" aria-live="polite">
              <span className="day7-document-category">
                {documentState.document.category}
              </span>
              <h3>{documentState.document.title}</h3>
              <p>{documentState.document.body}</p>
              <span className="day7-document-updated">
                {documentState.document.updated}
              </span>
            </article>
          ) : documentState.status === "error" &&
            documentState.id === selectedDocumentId ? (
            <p className="day7-document-message day7-document-error" role="alert">
              {documentState.message}
            </p>
          ) : (
            <p className="day7-document-message" role="status" aria-live="polite">
              <span className="day7-doc-spinner" aria-hidden="true" />
              Loading {selectedDocumentId === "account-access" ? "account access" : "billing basics"}…
            </p>
          )}

          <p className="day7-cleanup-hint">
            Each document has a random load time (up to 1 second). Check the
            console for effect setup and cleanup logs.
          </p>
        </section>

        <section className="day7-notes" aria-label="What to notice">
          <div>
            <span className="day7-note-number">01</span>
            <p>
              <strong>Four visible states</strong>
              <span>Idle, sending, error, and done each render differently.</span>
            </p>
          </div>
          <div>
            <span className="day7-note-number">02</span>
            <p>
              <strong>One source of truth</strong>
              <span>The textarea is controlled by React state.</span>
            </p>
          </div>
          <div>
            <span className="day7-note-number">03</span>
            <p>
              <strong>Effects clean up</strong>
              <span>The timer stops and document requests abort on change.</span>
            </p>
          </div>
        </section>

        <p className="day7-footnote">
          Local demo only · Sends are simulated and may fail one time in three.
        </p>
      </div>
    </main>
  );
}

const styles = `
  .day7-page {
    --ink: #17233c;
    --muted: #64708a;
    --line: #e6eaf2;
    --blue: #3658d4;
    --blue-dark: #2949bd;
    min-height: 100vh;
    background:
      radial-gradient(ellipse at 50% 0%, rgba(221, 229, 255, .62), transparent 42%),
      #f5f7fb;
    color: var(--ink);
    font-family: "DM Sans", "Segoe UI", sans-serif;
  }
  .day7-page * { box-sizing: border-box; }
  .day7-page button, .day7-page textarea { font: inherit; }
  .day7-topbar {
    display: flex;
    height: 72px;
    align-items: center;
    justify-content: space-between;
    padding: 0 max(28px, calc((100% - 1080px) / 2));
    border-bottom: 1px solid rgba(226, 231, 242, .85);
    background: rgba(255, 255, 255, .78);
  }
  .day7-brand {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    color: var(--ink);
    font-size: 15px;
    font-weight: 750;
    text-decoration: none;
  }
  .day7-brand-mark {
    display: grid;
    width: 32px;
    height: 32px;
    place-items: center;
    border-radius: 10px;
    background: var(--blue);
    color: white;
    font-size: 16px;
    font-weight: 800;
  }
  .day7-session {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: #78839a;
    font-size: 12px;
    font-weight: 600;
  }
  .day7-session-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #35a878;
    box-shadow: 0 0 0 3px #e6f5ee;
  }
  .day7-content {
    width: min(100% - 40px, 680px);
    margin: 0 auto;
    padding: 68px 0 34px;
  }
  .day7-intro { margin-bottom: 30px; text-align: center; }
  .day7-eyebrow {
    margin: 0 0 15px;
    color: var(--blue);
    font-size: 10px;
    font-weight: 800;
    letter-spacing: .16em;
  }
  .day7-intro h1 {
    margin: 0;
    font-family: "Manrope", "Segoe UI", sans-serif;
    font-size: clamp(35px, 7vw, 48px);
    font-weight: 800;
    letter-spacing: -.055em;
    line-height: 1.12;
  }
  .day7-intro h1 span { color: #75819b; }
  .day7-lede {
    max-width: 470px;
    margin: 17px auto 0;
    color: var(--muted);
    font-size: 14px;
    line-height: 1.7;
  }
  .day7-exercise-tags {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 8px;
    margin-top: 20px;
  }
  .day7-exercise-tags span {
    padding: 7px 11px;
    border: 1px solid #e0e6f5;
    border-radius: 999px;
    background: rgba(255, 255, 255, .66);
    color: #586681;
    font-size: 11px;
    font-weight: 650;
  }
  .day7-card {
    padding: 25px;
    border: 1px solid rgba(225, 230, 240, .9);
    border-radius: 18px;
    background: #fff;
    box-shadow: 0 18px 55px rgba(34, 49, 91, .08), 0 2px 6px rgba(34, 49, 91, .03);
  }
  .day7-card-heading {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 23px;
  }
  .day7-assistant-icon {
    display: grid;
    width: 42px;
    height: 42px;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 13px;
    background: #edf1ff;
    color: var(--blue);
  }
  .day7-assistant-icon svg { width: 21px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
  .day7-card-heading h2 { margin: 0; font-size: 15px; font-weight: 750; }
  .day7-card-heading p { margin: 4px 0 0; color: var(--muted); font-size: 12px; }
  .day7-demo-badge {
    margin-left: auto;
    padding: 5px 8px;
    border-radius: 6px;
    background: #f2f4f8;
    color: #7d879a;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: .1em;
  }
  .day7-form label {
    display: block;
    margin-bottom: 8px;
    color: #34415c;
    font-size: 12px;
    font-weight: 700;
  }
  .day7-form textarea {
    display: block;
    width: 100%;
    min-height: 112px;
    resize: vertical;
    padding: 13px 14px;
    border: 1px solid #dfe4ed;
    border-radius: 10px;
    outline: none;
    background: #fcfdff;
    color: var(--ink);
    font-size: 13px;
    line-height: 1.6;
    transition: border-color .16s, box-shadow .16s, background .16s;
  }
  .day7-form textarea::placeholder { color: #a0a9ba; }
  .day7-form textarea:focus {
    border-color: #8398eb;
    background: white;
    box-shadow: 0 0 0 3px rgba(54, 88, 212, .1);
  }
  .day7-form textarea:disabled { cursor: wait; opacity: .72; }
  .day7-form textarea[aria-invalid="true"] { border-color: #e2a2a3; }
  .day7-field-meta {
    display: flex;
    min-height: 20px;
    justify-content: space-between;
    gap: 12px;
    padding-top: 6px;
  }
  .day7-validation { color: #b64046; font-size: 11px; }
  .day7-count, .day7-hint { color: #8b95a8; font-size: 10px; }
  .day7-hint { margin: 3px 0 15px; }
  .day7-submit {
    display: inline-flex;
    min-height: 42px;
    align-items: center;
    justify-content: center;
    gap: 10px;
    padding: 0 16px;
    border: 0;
    border-radius: 9px;
    background: var(--blue);
    color: #fff;
    cursor: pointer;
    font-size: 12px;
    font-weight: 700;
    transition: background .16s, transform .16s, box-shadow .16s;
  }
  .day7-submit:hover:not(:disabled) {
    transform: translateY(-1px);
    background: var(--blue-dark);
    box-shadow: 0 5px 14px rgba(54, 88, 212, .22);
  }
  .day7-submit:focus-visible { outline: 3px solid #b9c7ff; outline-offset: 2px; }
  .day7-submit:disabled { cursor: wait; opacity: .72; }
  .day7-submit svg { width: 16px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
  .day7-button-spinner, .day7-spinner {
    width: 14px;
    height: 14px;
    border: 2px solid currentColor;
    border-right-color: transparent;
    border-radius: 50%;
    animation: day7-spin .7s linear infinite;
  }
  .day7-state-panel {
    display: flex;
    min-height: 66px;
    align-items: center;
    gap: 12px;
    margin-top: 19px;
    padding: 12px 14px;
    border: 1px solid #e8ebf2;
    border-radius: 11px;
    background: #f8f9fc;
    color: #53617b;
  }
  .day7-state-panel strong, .day7-state-detail { display: block; }
  .day7-state-panel strong { margin-bottom: 3px; color: #34415c; font-size: 11px; }
  .day7-state-detail { color: #748098; font-size: 11px; line-height: 1.5; overflow-wrap: anywhere; }
  .day7-state-icon {
    display: grid;
    width: 30px;
    height: 30px;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 9px;
    background: #eaedf5;
    color: #72809c;
  }
  .day7-state-icon svg { width: 16px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
  .day7-state-sending { border-color: #dce4ff; background: #f5f7ff; }
  .day7-state-sending .day7-spinner { flex: 0 0 auto; color: var(--blue); }
  .day7-state-error { border-color: #f1dada; background: #fff8f8; }
  .day7-state-error .day7-state-icon { background: #fdecec; color: #bf5559; }
  .day7-state-error strong { color: #a33e43; }
  .day7-state-done { border-color: #d9eee3; background: #f5fbf7; }
  .day7-state-done .day7-state-icon { background: #e4f4eb; color: #29855c; }
  .day7-state-done strong { color: #28714f; }
  .day7-document-card {
    margin-top: 18px;
    padding: 23px 25px;
    border: 1px solid rgba(225, 230, 240, .9);
    border-radius: 16px;
    background: #fff;
    box-shadow: 0 10px 32px rgba(34, 49, 91, .045);
  }
  .day7-document-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }
  .day7-document-eyebrow {
    margin: 0 0 7px;
    color: var(--blue);
    font-size: 9px;
    font-weight: 800;
    letter-spacing: .12em;
  }
  .day7-document-heading h2 {
    margin: 0;
    color: #27344e;
    font-size: 15px;
    font-weight: 750;
  }
  .day7-document-heading > div > p:last-child {
    margin: 5px 0 0;
    color: #7d879a;
    font-size: 11px;
    line-height: 1.5;
  }
  .day7-doc-icon {
    display: grid;
    width: 38px;
    height: 38px;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 11px;
    background: #edf1ff;
    color: var(--blue);
  }
  .day7-doc-icon svg {
    width: 20px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .day7-document-tabs {
    display: flex;
    gap: 7px;
    margin-top: 18px;
    padding-bottom: 13px;
    border-bottom: 1px solid #edf0f5;
  }
  .day7-document-tab {
    min-height: 32px;
    padding: 0 11px;
    border: 1px solid #e6eaf2;
    border-radius: 7px;
    background: #fff;
    color: #68748d;
    cursor: pointer;
    font-size: 10px;
    font-weight: 650;
    transition: border-color .16s, color .16s, background .16s;
  }
  .day7-document-tab:hover { border-color: #b7c3ed; color: var(--blue); }
  .day7-document-tab[aria-pressed="true"] {
    border-color: #d7dfff;
    background: #f3f5ff;
    color: var(--blue);
  }
  .day7-document-tab:focus-visible { outline: 3px solid #b9c7ff; outline-offset: 2px; }
  .day7-document-body { padding: 17px 2px 2px; }
  .day7-document-category {
    color: #8792a8;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: .12em;
  }
  .day7-document-body h3 {
    margin: 7px 0 8px;
    color: #34415c;
    font-size: 13px;
    font-weight: 750;
  }
  .day7-document-body > p {
    margin: 0;
    color: #69758d;
    font-size: 11px;
    line-height: 1.75;
  }
  .day7-document-updated {
    display: inline-block;
    margin-top: 10px;
    color: #9aa3b2;
    font-size: 9px;
  }
  .day7-document-message {
    display: flex;
    min-height: 85px;
    align-items: center;
    gap: 10px;
    margin: 0;
    color: #75819a;
    font-size: 11px;
  }
  .day7-document-error { color: #a33e43; }
  .day7-doc-spinner {
    width: 14px;
    height: 14px;
    flex: 0 0 auto;
    border: 2px solid #dfe5fb;
    border-top-color: var(--blue);
    border-radius: 50%;
    animation: day7-spin .7s linear infinite;
  }
  .day7-cleanup-hint {
    margin: 0;
    padding-top: 10px;
    border-top: 1px solid #edf0f5;
    color: #98a1b1;
    font-size: 9px;
    line-height: 1.5;
  }
  .day7-notes {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 14px;
    margin-top: 23px;
  }
  .day7-notes > div { display: flex; align-items: flex-start; gap: 9px; }
  .day7-note-number { padding-top: 2px; color: #8595d0; font-size: 10px; font-weight: 800; }
  .day7-notes p { margin: 0; }
  .day7-notes strong, .day7-notes p span { display: block; }
  .day7-notes strong { margin-bottom: 4px; color: #46536c; font-size: 10px; }
  .day7-notes p span { color: #8791a5; font-size: 10px; line-height: 1.5; }
  .day7-footnote { margin: 24px 0 0; color: #98a1b1; font-size: 10px; text-align: center; }
  @keyframes day7-spin { to { transform: rotate(360deg); } }
  @media (max-width: 600px) {
    .day7-topbar { height: 64px; padding: 0 18px; }
    .day7-content { width: min(100% - 28px, 500px); padding-top: 46px; }
    .day7-intro { margin-bottom: 23px; }
    .day7-card, .day7-document-card { padding: 18px; border-radius: 15px; }
    .day7-notes { grid-template-columns: 1fr; gap: 13px; padding: 0 4px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .day7-page *, .day7-page *::before, .day7-page *::after {
      animation-duration: .01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: .01ms !important;
    }
  }
`;
