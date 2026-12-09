import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "./api";

export const documentListKey = ["documents"] as const;
export const documentQueryKey = (limit: number) =>
  [...documentListKey, { limit }] as const;

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: true,
      retry: (failureCount, error) => {
        if (error instanceof ApiError) {
          if (error.status !== undefined) return error.status >= 500 && failureCount < 2;
          return error.kind === "network" && failureCount < 2;
        }

        return failureCount < 1;
      },
      retryDelay: (attempt) => Math.min(1000 * 2 ** attempt, 5000),
    },
  },
});
