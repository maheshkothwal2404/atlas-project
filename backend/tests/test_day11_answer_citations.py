from types import SimpleNamespace

import numpy as np
import pytest
from pydantic import ValidationError

import backend.playground.day11_answer_citations as answer_module
from backend.playground.day11_answer_citations import (
    NOT_FOUND,
    Answer,
    Hit,
    ask,
    check,
    cited,
    generate_answer,
    render_prompt,
    to_strict_json_schema,
)


class FakeCollection:
    def __init__(self, result: dict) -> None:
        self.result = result
        self.query_options = None

    def count(self) -> int:
        return len(self.result["ids"][0])

    def query(self, **options: object) -> dict:
        self.query_options = options
        return self.result


def one_hit_result(distance: float = 0.2, team: str = "network") -> dict:
    return {
        "ids": [["kb-42:1"]],
        "documents": [["VPN drops at home. Lower the MTU to 1400."]],
        "metadatas": [[{"title": "VPN guide", "team": team}]],
        "distances": [[distance]],
    }


def fake_embed(_: list[str]) -> np.ndarray:
    return np.array([[3.0, 4.0]], dtype=np.float32)


def test_cited_extracts_source_numbers() -> None:
    assert cited("Use the VPN setting [1], then reconnect [2].") == {1, 2}


def test_check_refuses_missing_or_invented_citations() -> None:
    hits = [Hit("kb-42:1", "VPN guide", "MTU is 1400.", "network", 0.8)]

    assert check(Answer(text="Set MTU to 1400 [1].", found=True), hits).found
    assert check(Answer(text="Set MTU to 1400.", found=True), hits) == NOT_FOUND
    assert check(Answer(text="Set MTU to 1400 [2].", found=True), hits) == NOT_FOUND
    assert check(Answer(text="No answer.", found=False), hits) == NOT_FOUND


def test_prompt_renders_numbered_source_and_question() -> None:
    hit = Hit("kb-42:1", "VPN guide", "Lower the MTU to 1400.", "network", 0.8)

    prompt = render_prompt("How do I fix VPN drops?", [hit])

    assert '<source id="1" title="VPN guide">' in prompt
    assert "Lower the MTU to 1400." in prompt
    assert "<question>How do I fix VPN drops?</question>" in prompt


def test_answer_json_schema_is_strict() -> None:
    schema = to_strict_json_schema(Answer)

    assert schema["required"] == ["text", "found"]
    assert schema["additionalProperties"] is False
    assert "title" not in schema


def test_ask_generates_and_checks_cited_answer() -> None:
    collection = FakeCollection(one_hit_result())
    prompts: list[str] = []

    def generate(prompt: str) -> Answer:
        prompts.append(prompt)
        return Answer(text="Lower the MTU to 1400 [1].", found=True)

    answer, hits = ask(
        "How do I fix VPN drops?",
        collection=collection,
        embed=fake_embed,
        generate=generate,
    )

    assert answer.found
    assert len(hits) == 1
    assert collection.query_options["where"] == {"status": "published"}
    np.testing.assert_allclose(
        collection.query_options["query_embeddings"],
        [[0.6, 0.8]],
    )
    assert len(prompts) == 1


@pytest.mark.parametrize("distance", [0.71, 0.9])
def test_ask_returns_not_found_without_calling_model_for_weak_hits(
    distance: float,
) -> None:
    collection = FakeCollection(one_hit_result(distance=distance))
    calls = 0

    def generate(_: str) -> Answer:
        nonlocal calls
        calls += 1
        return Answer(text="Unsupported [1].", found=True)

    answer, hits = ask(
        "What is the capital of Mars?",
        collection=collection,
        embed=fake_embed,
        generate=generate,
    )

    assert answer == NOT_FOUND
    assert hits == []
    assert calls == 0


def test_ask_applies_team_filter_and_rejects_bad_citation() -> None:
    collection = FakeCollection(one_hit_result(team="hardware"))

    def generate(_: str) -> Answer:
        return Answer(text="Use the setting [4].", found=True)

    answer, _ = ask(
        "How do I fix the laptop?",
        collection=collection,
        embed=fake_embed,
        generate=generate,
        team="hardware",
    )

    assert answer == NOT_FOUND
    assert collection.query_options["where"] == {
        "$and": [{"team": "hardware"}, {"status": "published"}]
    }


def test_answer_schema_requires_both_fields() -> None:
    with pytest.raises(ValidationError):
        Answer.model_validate({"text": "Missing found"})


def test_generate_answer_requests_and_parses_strict_schema(monkeypatch) -> None:
    recorded: dict[str, object] = {}

    def fake_completion(
        client: object,
        task_name: str,
        model: str,
        **parameters: object,
    ) -> SimpleNamespace:
        recorded.update(
            task_name=task_name,
            model=model,
            parameters=parameters,
        )
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"text":"Set MTU to 1400 [1].","found":true}'
                    )
                )
            ]
        )

    monkeypatch.setattr(answer_module, "tracked_chat_completion", fake_completion)

    answer = generate_answer(object(), "example-model", "rendered prompt")

    assert answer == Answer(text="Set MTU to 1400 [1].", found=True)
    assert recorded["task_name"] == "day11_rag.try_it_4"
    assert recorded["model"] == "example-model"
    assert recorded["parameters"]["response_format"]["type"] == "json_schema"
