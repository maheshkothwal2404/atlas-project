import pytest
from fastapi.testclient import TestClient

from backend.playground.documents_api import create_app


@pytest.fixture
def client(tmp_path) -> TestClient:
    app = create_app(database_path=tmp_path / "atlas.sqlite3")
    with TestClient(app) as test_client:
        yield test_client


def test_list_documents_returns_the_atlas_documents(client: TestClient) -> None:
    response = client.get("/documents")

    assert response.status_code == 200
    documents = response.json()
    assert len(documents) == 2
    assert {document["id"] for document in documents} == {
        "account-access",
        "billing-basics",
    }


def test_list_documents_validates_limit(client: TestClient) -> None:
    response = client.get("/documents?limit=0")

    assert response.status_code == 422


def test_create_document_returns_created_document_and_adds_it_to_list(
    client: TestClient,
) -> None:
    created = client.post(
        "/documents",
        json={
            "title": "Shipping policy",
            "category": "Orders",
            "summary": "How to track and update a shipment.",
        },
    )

    assert created.status_code == 201
    assert created.json() == {
        "id": "shipping-policy",
        "title": "Shipping policy",
        "category": "Orders",
        "summary": "How to track and update a shipment.",
    }
    assert len(client.get("/documents").json()) == 3


def test_create_document_rejects_invalid_input(client: TestClient) -> None:
    response = client.post(
        "/documents",
        json={"title": "x", "category": "Orders", "summary": "short"},
    )

    assert response.status_code == 422


def test_get_document_returns_document(client: TestClient) -> None:
    response = client.get("/documents/account-access")

    assert response.status_code == 200
    assert response.json()["id"] == "account-access"


def test_get_missing_document_returns_not_found(client: TestClient) -> None:
    response = client.get("/documents/missing-document")

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found"


def test_delete_document_removes_it_from_list_and_search(client: TestClient) -> None:
    created = client.post(
        "/documents",
        json={
            "title": "Shipping policy",
            "category": "Orders",
            "summary": "How to track and update a shipment.",
        },
    )
    document_id = created.json()["id"]

    deleted = client.delete(f"/documents/{document_id}")

    assert deleted.status_code == 200
    assert deleted.json()["id"] == document_id
    assert client.get(f"/documents/{document_id}").status_code == 404
    assert all(
        document["id"] != document_id
        for document in client.get("/documents").json()
    )
    assert client.post(
        "/documents/search",
        json={"query": "shipping"},
    ).json() == []


def test_delete_missing_document_returns_not_found(client: TestClient) -> None:
    response = client.delete("/documents/missing-document")

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found"


def test_search_documents_matches_query(client: TestClient) -> None:
    response = client.post(
        "/documents/search",
        json={"query": "billing"},
    )

    assert response.status_code == 200
    assert [document["id"] for document in response.json()] == ["billing-basics"]


def test_search_documents_matches_record_id(client: TestClient) -> None:
    response = client.post(
        "/documents/search",
        json={"query": "account-access"},
    )

    assert response.status_code == 200
    assert [document["id"] for document in response.json()] == ["account-access"]


def test_search_documents_matches_question_from_chat_suggestion(
    client: TestClient,
) -> None:
    response = client.post(
        "/documents/search",
        json={"query": "How do I reset my password?"},
    )

    assert response.status_code == 200
    assert [document["id"] for document in response.json()] == ["account-access"]


def test_search_documents_rejects_empty_query(client: TestClient) -> None:
    response = client.post(
        "/documents/search",
        json={"query": ""},
    )

    assert response.status_code == 422


def test_cors_preflight_allows_configured_frontend_origin(tmp_path) -> None:
    app = create_app(
        ["http://localhost:5173"],
        database_path=tmp_path / "atlas.sqlite3",
    )
    with TestClient(app) as client:
        response = client.options(
            "/documents/search",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "DELETE" in response.headers["access-control-allow-methods"]


def test_cors_does_not_allow_unconfigured_origin(tmp_path) -> None:
    app = create_app(
        ["http://localhost:5173"],
        database_path=tmp_path / "atlas.sqlite3",
    )
    with TestClient(app) as test_client:
        response = test_client.get(
            "/documents",
            headers={"Origin": "http://localhost:4173"},
        )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_no_cors_app_does_not_add_cors_middleware(tmp_path) -> None:
    app = create_app(
        database_path=tmp_path / "atlas.sqlite3",
        cors_enabled=False,
    )
    with TestClient(app) as client:
        response = client.get(
            "/documents",
            headers={"Origin": "http://localhost:5173"},
        )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_created_documents_survive_api_restart(tmp_path) -> None:
    database_path = tmp_path / "atlas.sqlite3"
    payload = {
        "title": "Shipping policy",
        "category": "Orders",
        "summary": "How to track and update a shipment.",
    }

    with TestClient(create_app(database_path=database_path)) as first_client:
        created = first_client.post("/documents", json=payload)
        assert created.status_code == 201
        document_id = created.json()["id"]

    with TestClient(create_app(database_path=database_path)) as restarted_client:
        saved = restarted_client.get(f"/documents/{document_id}")
        search = restarted_client.post(
            "/documents/search",
            json={"query": "shipping"},
        )

    assert saved.status_code == 200
    assert saved.json() == {"id": document_id, **payload}
    assert [document["id"] for document in search.json()] == [document_id]


def test_duplicate_document_titles_get_unique_ids(client: TestClient) -> None:
    payload = {
        "title": "Shipping policy",
        "category": "Orders",
        "summary": "How to track and update a shipment.",
    }

    first = client.post("/documents", json=payload)
    second = client.post("/documents", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == "shipping-policy"
    assert second.json()["id"] == "shipping-policy-2"
