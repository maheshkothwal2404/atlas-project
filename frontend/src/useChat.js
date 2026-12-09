import { useEffect, useRef, useState } from "react";
import { searchDocuments } from "./api.js";

const MIN_QUESTION_LENGTH = 3;
const MAX_QUESTION_LENGTH = 200;

function validateQuestion(question) {
  const length = question.trim().length;

  if (length === 0) return "Write a question before sending.";
  if (length < MIN_QUESTION_LENGTH) {
    return `Add at least ${MIN_QUESTION_LENGTH} characters to your question.`;
  }
  if (length > MAX_QUESTION_LENGTH) {
    return `Keep your question under ${MAX_QUESTION_LENGTH} characters.`;
  }

  return "";
}

function formatDocumentReply(documents) {
  if (documents.length === 0) {
    return {
      content:
        "I couldn’t find a matching support document. Try a shorter search with a key word such as “password”, “invoice”, or “billing”.",
      sources: [],
    };
  }

  return {
    content:
      documents.length === 1
        ? "I found a support document that may help:"
        : `I found ${documents.length} support documents that may help:`,
    sources: documents,
  };
}

export function useChat() {
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [status, setStatus] = useState("idle");
  const [error, setError] = useState("");
  const [hasSubmitted, setHasSubmitted] = useState(false);
  const nextId = useRef(1);
  const activeRequest = useRef(null);

  useEffect(
    () => () => {
      activeRequest.current?.abort();
    },
    [],
  );

  const validationError = hasSubmitted ? validateQuestion(draft) : "";

  async function sendQuestion(question, addUserMessage) {
    const controller = new AbortController();
    activeRequest.current?.abort();
    activeRequest.current = controller;

    if (addUserMessage) {
      setMessages((current) => [
        ...current,
        { id: nextId.current++, role: "user", content: question },
      ]);
    }

    setStatus("sending");
    setError("");

    try {
      const documents = await searchDocuments(question, controller.signal);
      if (controller.signal.aborted) return;

      const reply = formatDocumentReply(documents);
      setMessages((current) => [
        ...current,
        { id: nextId.current++, role: "assistant", ...reply },
      ]);
      setDraft("");
      setHasSubmitted(false);
      setStatus("idle");
    } catch (requestError) {
      if (controller.signal.aborted) return;

      setError(
        requestError instanceof Error
          ? requestError.message
          : "Something went wrong. Please try again.",
      );
      setStatus("error");
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null;
      }
    }
  }

  async function submit(event) {
    event?.preventDefault();
    setHasSubmitted(true);

    if (status === "sending") return;

    const question = draft.trim();
    if (validateQuestion(question)) return;

    await sendQuestion(question, true);
  }

  async function retry() {
    if (status !== "error" || !draft.trim()) return;
    await sendQuestion(draft.trim(), false);
  }

  function resetChat() {
    activeRequest.current?.abort();
    activeRequest.current = null;
    setMessages([]);
    setDraft("");
    setStatus("idle");
    setError("");
    setHasSubmitted(false);
  }

  function updateDraft(value) {
    setDraft(value);
    if (hasSubmitted) setHasSubmitted(false);
    if (status === "error") {
      setStatus("idle");
      setError("");
    }
  }

  return {
    messages,
    draft,
    status,
    error,
    validationError,
    submit,
    retry,
    resetChat,
    updateDraft,
  };
}
