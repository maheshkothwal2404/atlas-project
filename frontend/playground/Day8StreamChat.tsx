import { useEffect, useState, type FormEvent } from "react";
import { useDocumentSearch } from "./useDocuments";
import { useStream } from "./useStream";
import "./Day8StreamChat.css";

export default function Day8StreamChat() {
  const [question, setQuestion] = useState("");
  const [debouncedQuestion, setDebouncedQuestion] = useState("");
  const [selectedDocumentId, setSelectedDocumentId] = useState("");
  const [sentQuestion, setSentQuestion] = useState("");
  const [failMode, setFailMode] = useState(false);
  const stream = useStream();
  const isStreaming = stream.status === "streaming";
  const suggestions = useDocumentSearch(debouncedQuestion);

  useEffect(() => {
    const timer = window.setTimeout(
      () => setDebouncedQuestion(question.trim()),
      250,
    );
    return () => window.clearTimeout(timer);
  }, [question]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const prompt = question.trim();
    if (!prompt || isStreaming) return;
    setSentQuestion(prompt);
    setQuestion("");
    void stream.start(prompt, failMode);
  }

  function retry() {
    setFailMode(false);
    void stream.start(sentQuestion, false);
  }

  const statusText = {
    idle: "Ready to stream",
    streaming: "Assistant is responding…",
    done: "Response complete",
    stopped: "Stream stopped",
    error: "Stream interrupted",
  }[stream.status];

  return (
    <main className="stream-chat-page">
      <header className="stream-chat-topbar">
        <a className="stream-chat-brand" href="/" aria-label="Atlas Copilot home">
          <span className="stream-chat-brand-mark">A</span>
          <span>Atlas Copilot</span>
        </a>
        <nav aria-label="Day 8 exercises">
          <a href="/playground/day8-cancel">Try it 4 · Cancel</a>
          <a href="/playground/day8-cache">Try it 3 · Cache</a>
        </nav>
      </header>

      <div className="stream-chat-content">
        <section className="stream-chat-intro">
          <p className="stream-chat-eyebrow">DAY 8 · TRY IT 6</p>
          <h1>
            Chat, as it happens.
            <br />
            <span>One token at a time.</span>
          </h1>
          <p>
            Watch a server-sent event stream arrive live. Stop it, or simulate
            a server error and retry without losing the partial response.
          </p>
        </section>

        <section className="stream-chat-card" aria-label="Streaming chat demo">
          <div className="stream-chat-heading">
            <div className="stream-chat-avatar" aria-hidden="true">A</div>
            <div>
              <strong>Atlas document search</strong>
              <span>Saved records · Server-sent events</span>
            </div>
            <span className={`stream-chat-status stream-${stream.status}`} role="status">
              <span />
              {statusText}
            </span>
          </div>

          <div className="stream-chat-transcript" aria-live="polite">
            {sentQuestion ? (
              <div className="stream-chat-user-message">
                <span>You</span>
                <p>{sentQuestion}</p>
              </div>
            ) : null}
            {stream.text ? (
              <div className="stream-chat-assistant-message">
                <span>Atlas</span>
                <p>{stream.text}{isStreaming ? <span className="stream-cursor" /> : null}</p>
              </div>
            ) : isStreaming ? (
              <div className="stream-chat-waiting">
                <span className="stream-chat-spinner" />
                Connecting to the stream…
              </div>
            ) : stream.status === "idle" ? (
              <div className="stream-chat-placeholder">
                Send a message to see the response stream in real time.
              </div>
            ) : null}
            {stream.status === "error" ? (
              <div className="stream-chat-error" role="alert">
                <p>{stream.error}</p>
                <button type="button" onClick={retry}>Retry response</button>
                <small>Your partial response is kept above. Retry starts a fresh stream.</small>
              </div>
            ) : null}
            {stream.status === "stopped" ? (
              <p className="stream-chat-stopped">Generation stopped. The text received so far is kept.</p>
            ) : null}
          </div>

          <form className="stream-chat-form" onSubmit={submit}>
            <label className="stream-chat-sr-only" htmlFor="stream-chat-prompt">Your message</label>
            <input
              id="stream-chat-prompt"
              value={question}
              onChange={(event) => {
                setQuestion(event.target.value);
                setSelectedDocumentId("");
              }}
              placeholder="Ask Atlas something…"
              disabled={isStreaming}
              autoComplete="off"
              aria-autocomplete="list"
              aria-controls="stream-chat-suggestions"
              aria-expanded={
                !selectedDocumentId &&
                suggestions.data !== undefined &&
                suggestions.data.length > 0
              }
            />
            {isStreaming ? (
              <button className="stream-chat-stop" type="button" onClick={stream.stop}>
                Stop
              </button>
            ) : (
              <button
                className="stream-chat-send"
                type="submit"
                disabled={!question.trim()}
              >
                Send
              </button>
            )}
          </form>

          {!selectedDocumentId && question.trim().length > 0 ? (
            <div className="stream-chat-suggestions">
              {suggestions.isPending ? (
                <p className="stream-chat-suggestion-status" role="status">
                  Finding matching records…
                </p>
              ) : suggestions.isError ? (
                <p className="stream-chat-suggestion-error" role="alert">
                  Could not load record suggestions: {suggestions.error.message}
                </p>
              ) : suggestions.data?.length ? (
                <>
                  <p className="stream-chat-suggestion-label">
                    Matching records · select an ID
                  </p>
                  <div
                    id="stream-chat-suggestions"
                    className="stream-chat-suggestion-list"
                    role="listbox"
                    aria-label="Matching saved records"
                  >
                    {suggestions.data.map((document) => (
                      <button
                        key={document.id}
                        className="stream-chat-suggestion"
                        type="button"
                        role="option"
                        aria-selected={false}
                        onClick={() => {
                          setQuestion(document.id);
                          setSelectedDocumentId(document.id);
                        }}
                      >
                        <code>{document.id}</code>
                        <span>{document.title}</span>
                      </button>
                    ))}
                  </div>
                </>
              ) : debouncedQuestion ? (
                <p className="stream-chat-suggestion-status">
                  No matching records. Try another word or ID.
                </p>
              ) : null}
            </div>
          ) : selectedDocumentId ? (
            <p className="stream-chat-selected-record" role="status">
              Selected record ID: <code>{selectedDocumentId}</code>. Press Send
              to stream its details.
            </p>
          ) : null}

          <label className="stream-chat-fail-toggle">
            <input
              type="checkbox"
              checked={failMode}
              disabled={isStreaming}
              onChange={(event) => setFailMode(event.target.checked)}
            />
            Simulate server error halfway through the stream
          </label>
          <p className="stream-chat-footnote">
            Your message searches saved documents by title, category, and summary.
            Matching records stream into the reply. Open DevTools → Network to
            inspect the stream.
          </p>
        </section>
      </div>
    </main>
  );
}
