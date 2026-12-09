import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type DocumentOut = components["schemas"]["Document"];
export type DocumentIn = components["schemas"]["DocumentIn"];
export const API_URL = import.meta.env.VITE_API_URL ?? "/api";

export const api = createClient<paths>({ baseUrl: API_URL });

export type ApiErrorKind =
  | "not_found"
  | "validation"
  | "timeout"
  | "network"
  | "server"
  | "http";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly kind: ApiErrorKind,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ApiResult<T> = {
  data?: T;
  error?: unknown;
  response: Response;
};

function getErrorMessage(error: unknown): string {
  if (typeof error === "object" && error !== null && "detail" in error) {
    const detail: unknown = error.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const firstMessage = detail.find(
        (item): item is { msg: string } =>
          typeof item === "object" &&
          item !== null &&
          "msg" in item &&
          typeof item.msg === "string",
      )?.msg;
      if (firstMessage) return firstMessage;
    }
  }

  return "The API request failed.";
}

export async function call<T>(request: Promise<ApiResult<T>>): Promise<T> {
  let result: ApiResult<T>;

  try {
    result = await request;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    if (error instanceof DOMException && error.name === "TimeoutError") {
      throw new ApiError("The request timed out after 3 seconds.", "timeout");
    }

    throw new ApiError(
      error instanceof Error ? error.message : "The API could not be reached.",
      "network",
    );
  }

  if (result.error !== undefined) {
    const status = result.response.status;
    const kind: ApiErrorKind =
      status === 404
        ? "not_found"
        : status === 422
          ? "validation"
          : status >= 500
            ? "server"
            : "http";

    throw new ApiError(getErrorMessage(result.error), kind, status);
  }

  if (result.data === undefined) {
    throw new ApiError("The API returned no response data.", "http", result.response.status);
  }

  return result.data;
}

export function listDocuments(limit = 20): Promise<DocumentOut[]> {
  return call(
    api.GET("/documents", {
      params: { query: { limit } },
    }),
  );
}

export function searchDocuments(query: string): Promise<DocumentOut[]> {
  return call(api.POST("/documents/search", { body: { query } }));
}

export function deleteDocument(docId: string): Promise<DocumentOut> {
  return call(
    api.DELETE("/documents/{doc_id}", {
      params: { path: { doc_id: docId } },
    }),
  );
}

export function getDocument(
  docId: string,
  signal?: AbortSignal,
): Promise<DocumentOut> {
  return call(
    api.GET("/documents/{doc_id}", {
      params: { path: { doc_id: docId } },
      signal,
    }),
  );
}

export function createDocument(input: DocumentIn): Promise<DocumentOut> {
  return call(api.POST("/documents", { body: input }));
}

type Assert<T extends true> = T;
type MisspelledRouteIsRejected = Assert<
  "/documnets" extends keyof paths ? false : true
>;
