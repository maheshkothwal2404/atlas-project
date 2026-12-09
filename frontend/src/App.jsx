import { useEffect, useRef } from "react";
import { useChat } from "./useChat.js";
import Day8Cors from "../playground/Day8Cors.tsx";
import Day8CancelRecover from "../playground/Day8CancelRecover.tsx";
import Day8QueryCache from "../playground/Day8QueryCache.tsx";
import Day8StreamChat from "../playground/Day8StreamChat.tsx";
import Day8TypedClient from "../playground/Day8TypedClient.tsx";
import Day9ApiCall from "../playground/Day9ApiCall.tsx";
import Day9RoutesGuard from "../playground/Day9RoutesGuard.tsx";
import "./App.css";

const SUGGESTIONS = [
  "How do I reset my password?",
  "Where can I find my latest invoice?",
  "I need help with my account",
];

function Icon({ name, size = 20 }) {
  const paths = {
    sparkles: (
      <>
        <path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3Z" />
        <path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z" />
      </>
    ),
    message: (
      <>
        <path d="M20 11.5a7.5 7.5 0 0 1-8 7.5 8.6 8.6 0 0 1-3.6-.8L4 20l1.2-3.3A7.2 7.2 0 0 1 4 12c0-4.1 3.6-7.5 8-7.5s8 3.1 8 7Z" />
        <path d="M8 12h.01M12 12h.01M16 12h.01" />
      </>
    ),
    plus: <path d="M12 5v14m-7-7h14" />,
    arrow: <path d="M4 10.5 12 3l8 7.5M12 4v17" />,
    send: (
      <>
        <path d="m21 3-7.2 18-3.9-7.9L2 9.2 21 3Z" />
        <path d="M21 3 9.9 13.1" />
      </>
    ),
    check: <path d="m5 12 4 4L19 6" />,
    book: (
      <>
        <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21V5.5Z" />
        <path d="M4 17.5A2.5 2.5 0 0 1 6.5 15H20M8 7h8m-8 4h6" />
      </>
    ),
    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    chevron: <path d="m9 18 6-6-6-6" />,
    refresh: (
      <>
        <path d="M20 7v5h-5M4 17v-5h5" />
        <path d="M5.6 9a7 7 0 0 1 11.6-2L20 12M4 12l2.8 5a7 7 0 0 0 11.6-2" />
      </>
    ),
  };

  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[name]}
    </svg>
  );
}

function App() {
  if (window.location.pathname === "/playground/day8-cors") {
    return <Day8Cors />;
  }
  if (window.location.pathname === "/playground/day8-client") {
    return <Day8TypedClient />;
  }
  if (window.location.pathname === "/playground/day8-cache") {
    return <Day8QueryCache />;
  }
  if (window.location.pathname === "/playground/day8-cancel") {
    return <Day8CancelRecover />;
  }
  if (window.location.pathname === "/playground/day8-stream") {
    return <Day8StreamChat />;
  }
  if (window.location.pathname.startsWith("/playground/day9-routes")) {
    return <Day9RoutesGuard />;
  }
  if (window.location.pathname === "/playground/day9-api") {
    return <Day9ApiCall />;
  }

  const {
    messages,
    draft,
    status,
    error,
    validationError,
    submit,
    retry,
    resetChat,
    updateDraft,
  } = useChat();
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);
  const isSending = status === "sending";
  const isEmpty = messages.length === 0;

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, status]);

  function chooseSuggestion(suggestion) {
    updateDraft(suggestion);
    textareaRef.current?.focus();
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="Atlas Copilot home">
          <span className="brand-mark">A</span>
          <span className="brand-name">atlas<span>.</span></span>
        </a>

        <button
          className="new-chat-button"
          type="button"
          onClick={resetChat}
        >
          <Icon name="plus" size={17} />
          <span>New conversation</span>
          <span className="shortcut">⌘ K</span>
        </button>

        <div className="sidebar-label">WORKSPACE</div>
        <div className="workspace-link active">
          <Icon name="message" size={17} />
          <span>Ask Atlas</span>
          <span className="active-indicator" />
        </div>

        <div className="sidebar-label recent-label">RECENT</div>
        <div className="recent-item">
          <span className="recent-dot" />
          <span>{isEmpty ? "Your conversations" : "Current conversation"}</span>
        </div>

        <div className="sidebar-bottom">
          <div className="local-note">
            <span className="local-note-icon">
              <Icon name="check" size={15} />
            </span>
            <span>
              <strong>Private by design</strong>
              <span>Your questions go to the Atlas API.</span>
            </span>
          </div>
          <div className="profile-button">
            <span className="avatar">M</span>
            <span className="profile-copy">
              <strong>My workspace</strong>
              <span>Local preview</span>
            </span>
            <span className="profile-menu">···</span>
          </div>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <Icon name="chevron" size={14} />
            <strong>Ask Atlas</strong>
          </div>
          <div className="topbar-right">
            <span className="local-status">
              <span className="status-dot" />
              Atlas API
            </span>
            <button
              className="help-button"
              type="button"
              aria-label="About this demo"
              title="Chat searches the Atlas support documents"
            >
              ?
            </button>
          </div>
        </header>

        <section className={`chat-area${isEmpty ? " chat-area-empty" : ""}`}>
          {isEmpty ? (
            <div className="welcome-panel">
              <div className="welcome-icon">
                <Icon name="sparkles" size={24} />
              </div>
              <p className="welcome-eyebrow">YOUR SUPPORT SIDEKICK</p>
              <h1>
                What can I help
                <br />
                <span>you figure out?</span>
              </h1>
              <p className="welcome-description">
                Ask a question to search the Atlas support documents.
              </p>
              <div className="suggestion-list" aria-label="Try asking">
                {SUGGESTIONS.map((suggestion) => (
                  <button
                    className="suggestion"
                    key={suggestion}
                    type="button"
                    onClick={() => chooseSuggestion(suggestion)}
                  >
                    <span>{suggestion}</span>
                    <Icon name="arrow" size={15} />
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="message-list" aria-live="polite">
              {messages.map((message) => (
                <article
                  className={`message-row message-${message.role}`}
                  key={message.id}
                >
                  {message.role === "assistant" ? (
                    <span className="message-avatar assistant-avatar">
                      <Icon name="sparkles" size={17} />
                    </span>
                  ) : null}
                  <div className="message-content">
                    <span className="message-author">
                      {message.role === "assistant" ? "Atlas" : "You"}
                    </span>
                    <p>{message.content}</p>
                    {message.sources?.length ? (
                      <ul className="message-sources" aria-label="Matching support documents">
                        {message.sources.map((source) => (
                          <li key={source.id}>
                            <strong>{source.title}</strong>
                            <span>{source.summary}</span>
                            <small>{source.category}</small>
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                  {message.role === "user" ? (
                    <span className="message-avatar user-avatar">M</span>
                  ) : null}
                </article>
              ))}

              {isSending ? (
                <div className="message-row message-assistant" role="status">
                  <span className="message-avatar assistant-avatar">
                    <Icon name="sparkles" size={17} />
                  </span>
                  <div className="message-content">
                    <span className="message-author">Atlas</span>
                    <div className="typing-indicator" aria-label="Atlas is typing">
                      <span />
                      <span />
                      <span />
                    </div>
                  </div>
                </div>
              ) : null}
              <div ref={messagesEndRef} />
            </div>
          )}
        </section>

        <div className="composer-wrap">
          {error ? (
            <div className="error-banner" role="alert">
              <span className="error-mark">!</span>
              <p>{error}</p>
              <button type="button" onClick={retry} disabled={isSending}>
                <Icon name="refresh" size={14} />
                Try again
              </button>
            </div>
          ) : null}

          <form className="composer" onSubmit={submit} noValidate>
            <label className="sr-only" htmlFor="chat-question">
              Your question
            </label>
            <textarea
              ref={textareaRef}
              id="chat-question"
              name="question"
              value={draft}
              onChange={(event) => updateDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              placeholder="Message Atlas..."
              maxLength={200}
              rows={2}
              aria-invalid={Boolean(validationError)}
              aria-describedby={
                validationError ? "validation-message composer-hint" : "composer-hint"
              }
              disabled={isSending}
            />
            {validationError ? (
              <p className="validation-message" id="validation-message">
                {validationError}
              </p>
            ) : null}
            <div className="composer-footer">
              <span className="composer-hint" id="composer-hint">
                <Icon name="book" size={14} />
                Searches Atlas support documents
              </span>
              <div className="composer-actions">
                <span className="character-count">{draft.length}/200</span>
                <button
                  className="send-button"
                  type="submit"
                  disabled={isSending}
                  aria-label={isSending ? "Sending message" : "Send message"}
                >
                  {isSending ? (
                    <span className="send-spinner" aria-hidden="true" />
                  ) : (
                    <Icon name="send" size={17} />
                  )}
                </button>
              </div>
            </div>
          </form>
          <p className="composer-disclaimer">
            <Icon name="clock" size={12} />
            Press Enter to send · Shift + Enter for a new line
          </p>
        </div>

        <footer className="app-footer">
          <span>Atlas Copilot</span>
          <span className="footer-separator">·</span>
          <span>Support, made simpler</span>
        </footer>
      </main>
    </div>
  );
}

export default App;
