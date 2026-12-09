import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  createDocument,
  deleteDocument,
  listDocuments,
  searchDocuments,
  type DocumentOut,
  type DocumentIn,
} from "./api";
import { documentListKey, documentQueryKey } from "./queryClient";

export function useDocuments(limit = 20) {
  return useQuery({
    queryKey: documentQueryKey(limit),
    queryFn: () => listDocuments(limit),
  });
}

export function useDocumentSearch(query: string) {
  const normalizedQuery = query.trim();

  return useQuery({
    queryKey: [...documentListKey, "search", normalizedQuery] as const,
    queryFn: () => searchDocuments(normalizedQuery),
    enabled: normalizedQuery.length > 0,
  });
}

export function useCreateDocument() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (input: DocumentIn) => createDocument(input),
    onSuccess: (document) => {
      queryClient.setQueryData(["document", document.id], document);
      return queryClient.invalidateQueries({ queryKey: documentListKey });
    },
  });
}

export function useDeleteDocument() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (docId: string) => deleteDocument(docId),
    onSuccess: (document) => {
      queryClient.setQueriesData<DocumentOut[]>(
        { queryKey: documentListKey },
        (documents) => documents?.filter((item) => item.id !== document.id),
      );
      queryClient.removeQueries({ queryKey: ["document", document.id] });
      return queryClient.invalidateQueries({ queryKey: documentListKey });
    },
  });
}
