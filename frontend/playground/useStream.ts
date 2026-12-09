import { useCallback, useEffect, useRef, useState } from "react";
import { readSSE } from "./sse";

type StreamStatus = "idle" | "streaming" | "done" | "stopped" | "error";

type StreamState = {
  status: StreamStatus;
  text: string;
  error: string;
};

const INITIAL_STATE: StreamState = {
  status: "idle",
  text: "",
  error: "",
};

const STREAM_URL = "/stream-demo/stream";

export function useStream() {
  const [state, setState] = useState(INITIAL_STATE);
  const controllerRef = useRef<AbortController | null>(null);

  const start = useCallback(async (query: string, fail = false) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setState({ status: "streaming", text: "", error: "" });

    try {
      const response = await fetch(
        `${STREAM_URL}${fail ? "?fail=true" : ""}`,
        {
          method: "POST",
          headers: {
            Accept: "text/event-stream",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ query }),
          signal: controller.signal,
        },
      );

      await readSSE(response, (token) => {
        if (controllerRef.current === controller) {
          setState((current) => ({ ...current, text: `${current.text}${token} ` }));
        }
      });

      if (controllerRef.current === controller) {
        setState((current) => ({ ...current, status: "done" }));
        controllerRef.current = null;
      }
    } catch (error) {
      if (controllerRef.current !== controller) return;

      controllerRef.current = null;
      if (error instanceof DOMException && error.name === "AbortError") {
        setState((current) => ({ ...current, status: "stopped" }));
      } else {
        setState((current) => ({
          ...current,
          status: "error",
          error: error instanceof Error ? error.message : "The stream failed.",
        }));
      }
    }
  }, []);

  const stop = useCallback(() => {
    const controller = controllerRef.current;
    if (!controller) return;

    controllerRef.current = null;
    controller.abort();
    setState((current) => ({ ...current, status: "stopped" }));
  }, []);

  useEffect(
    () => () => {
      controllerRef.current?.abort();
      controllerRef.current = null;
    },
    [],
  );

  return { ...state, start, stop };
}
