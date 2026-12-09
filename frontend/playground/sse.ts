export class StreamEventError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "StreamEventError";
  }
}

export async function readSSE(
  response: Response,
  onToken: (token: string) => void,
): Promise<void> {
  if (!response.ok) {
    throw new Error(`Stream request failed with HTTP ${response.status}.`);
  }
  if (!response.body) {
    throw new Error("The server returned an empty stream.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  function processFrame(frame: string) {
    let event = "message";
    const data: string[] = [];

    for (const line of frame.split(/\r?\n/)) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }

    if (event === "token" && data.length) {
      onToken(JSON.parse(data.join("\n")) as string);
    } else if (event === "error") {
      let message = data.join("\n");
      try {
        const parsed: unknown = JSON.parse(message);
        if (
          typeof parsed === "object" &&
          parsed !== null &&
          "message" in parsed &&
          typeof parsed.message === "string"
        ) {
          message = parsed.message;
        }
      } catch {
        if (!message) message = "The server reported a stream error.";
      }
      throw new StreamEventError(message);
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });

      let boundary = buffer.search(/\r?\n\r?\n/);
      while (boundary !== -1) {
        const frame = buffer.slice(0, boundary);
        const separator = buffer.slice(boundary).match(/^\r?\n\r?\n/)?.[0] ?? "\n\n";
        buffer = buffer.slice(boundary + separator.length);
        processFrame(frame);
        boundary = buffer.search(/\r?\n\r?\n/);
      }

      if (done) break;
    }

    if (buffer.trim()) processFrame(buffer);
  } finally {
    reader.releaseLock();
  }
}
