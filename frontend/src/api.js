const API_URL = import.meta.env.VITE_API_URL ?? "/api";

export async function searchDocuments(query, signal) {
  let response;

  try {
    response = await fetch(`${API_URL}/documents/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }

    throw new Error(
      "Could not reach the Atlas API. Start the backend and try again.",
      { cause: error },
    );
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      typeof body?.detail === "string"
        ? body.detail
        : response.status === 422
          ? "The question did not pass API validation."
          : `The Atlas API returned HTTP ${response.status}.`;

    throw new Error(detail);
  }

  if (
    !Array.isArray(body) ||
    !body.every(
      (document) =>
        typeof document?.id === "string" &&
        typeof document?.title === "string" &&
        typeof document?.category === "string" &&
        typeof document?.summary === "string",
    )
  ) {
    throw new Error("The Atlas API returned an invalid document response.");
  }

  return body;
}
