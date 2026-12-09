import os
import re
import sqlite3
from collections.abc import Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


class Document(BaseModel):
    id: str
    title: str
    category: str
    summary: str


class DocumentIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    category: str = Field(min_length=2, max_length=50)
    summary: str = Field(min_length=5, max_length=300)


class DocumentSearch(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class ErrorResponse(BaseModel):
    detail: str


DOCUMENTS = [
    Document(
        id="account-access",
        title="Getting back into your account",
        category="Account access",
        summary="Reset your password and troubleshoot sign-in issues.",
    ),
    Document(
        id="billing-basics",
        title="Understanding your latest invoice",
        category="Billing",
        summary="Find your billing period, payment method, and invoice details.",
    ),
]


class SQLiteDocumentStore:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    summary TEXT NOT NULL
                )
                """
            )
            connection.executemany(
                """
                INSERT OR IGNORE INTO documents (id, title, category, summary)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (document.id, document.title, document.category, document.summary)
                    for document in DOCUMENTS
                ],
            )

    def list_documents(self, limit: int | None = None) -> list[Document]:
        with self._connect() as connection:
            query = """
                SELECT id, title, category, summary
                FROM documents
                ORDER BY rowid
                """
            if limit is None:
                rows = connection.execute(query).fetchall()
            else:
                rows = connection.execute(query + " LIMIT ?", (limit,)).fetchall()
        return [Document.model_validate(dict(row)) for row in rows]

    def get_document(self, doc_id: str) -> Document | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, title, category, summary
                FROM documents
                WHERE id = ?
                """,
                (doc_id,),
            ).fetchone()
        return Document.model_validate(dict(row)) if row else None

    def delete_document(self, doc_id: str) -> Document | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, title, category, summary
                FROM documents
                WHERE id = ?
                """,
                (doc_id,),
            ).fetchone()
            if row is None:
                return None

            connection.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

        return Document.model_validate(dict(row))

    def create_document(self, request: DocumentIn) -> Document:
        base_id = re.sub(r"[^a-z0-9]+", "-", request.title.casefold()).strip("-")
        base_id = base_id[:48].rstrip("-") or "document"

        with self._connect() as connection:
            doc_id = base_id
            suffix = 2
            while connection.execute(
                "SELECT 1 FROM documents WHERE id = ?", (doc_id,)
            ).fetchone():
                doc_id = f"{base_id}-{suffix}"
                suffix += 1

            connection.execute(
                """
                INSERT INTO documents (id, title, category, summary)
                VALUES (?, ?, ?, ?)
                """,
                (doc_id, request.title, request.category, request.summary),
            )

        return Document(id=doc_id, **request.model_dump())


def create_app(
    cors_origins: Sequence[str] | None = None,
    database_path: str | Path | None = None,
    *,
    cors_enabled: bool = True,
) -> FastAPI:
    default_database_path = (
        Path(__file__).resolve().parents[2] / "data" / "atlas_documents.sqlite3"
    )
    store = SQLiteDocumentStore(
        database_path
        or os.getenv("ATLAS_DOCUMENTS_DB")
        or default_database_path
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        store.initialize()
        yield

    app = FastAPI(
        title="Atlas Documents API",
        version="0.1.0",
        lifespan=lifespan,
    )
    if cors_enabled:
        allowed_origins = (
            list(cors_origins)
            if cors_origins is not None
            else [
                origin.strip()
                for origin in os.getenv("ATLAS_CORS_ORIGINS", "").split(",")
                if origin.strip()
            ]
        )
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_methods=["GET", "POST", "DELETE"],
            allow_headers=["Content-Type", "Authorization"],
            max_age=600,
        )

    @app.get("/documents", response_model=list[Document])
    def list_documents(
        limit: int = Query(default=20, ge=1, le=100),
    ) -> list[Document]:
        return store.list_documents(limit)

    @app.get(
        "/documents/{doc_id}",
        response_model=Document,
        responses={404: {"model": ErrorResponse, "description": "Document not found"}},
    )
    def get_document(doc_id: str) -> Document:
        document = store.get_document(doc_id)
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found")
        return document

    @app.delete(
        "/documents/{doc_id}",
        response_model=Document,
        responses={404: {"model": ErrorResponse, "description": "Document not found"}},
    )
    def delete_document(doc_id: str) -> Document:
        document = store.delete_document(doc_id)
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found")
        return document

    @app.post(
        "/documents",
        response_model=Document,
        status_code=status.HTTP_201_CREATED,
    )
    def create_document(request: DocumentIn) -> Document:
        return store.create_document(request)

    @app.post("/documents/search", response_model=list[Document])
    def search_documents(request: DocumentSearch) -> list[Document]:
        ignored_terms = {
            "a",
            "an",
            "and",
            "can",
            "could",
            "do",
            "does",
            "find",
            "for",
            "help",
            "how",
            "i",
            "in",
            "is",
            "it",
            "me",
            "my",
            "of",
            "on",
            "please",
            "the",
            "to",
            "what",
            "where",
            "with",
            "would",
            "you",
            "your",
        }
        terms = [
            term
            for term in re.findall(r"[a-z0-9]+", request.query.casefold())
            if len(term) > 1 and term not in ignored_terms
        ]
        if not terms:
            return []

        ranked_documents = []
        for document in store.list_documents():
            searchable_text = (
                f"{document.id} {document.title} "
                f"{document.category} {document.summary}".casefold()
            )
            match_count = sum(term in searchable_text for term in terms)
            if match_count:
                ranked_documents.append((match_count, document))

        ranked_documents.sort(key=lambda result: result[0], reverse=True)
        return [document for _, document in ranked_documents]

    return app


app = create_app()
no_cors_app = create_app(cors_enabled=False)
