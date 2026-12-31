"""An answer cut short must never become a finished page (SPEC §5)."""

import json

import pytest
from d2u.generation.client import FakeResponses, ModelSpec
from d2u.generation.completeness import (
    expected_operations,
    missing_message,
    missing_operations,
)
from d2u.generation.exceptions import OutputValidationError
from d2u.generation.prompts import PromptSpec
from d2u.generation.runner import generate_for_bundle
from d2u.generation.strategies import GenerationConfig, GenerationResult, generate_llm
from d2u.schemas.docpage import Operation
from d2u.schemas.generated import GeneratedOperation
from d2u.sources.adapters.openapi import OpenApiAdapter
from d2u.sources.adapters.python import PythonAdapter

from tests.helpers import bundle_of, generated_operation, read_fixture

FAKE = ModelSpec(name="Fake", litellm_model="fake", max_input_tokens=1_000_000)
PROMPT = PromptSpec(
    language="openapi", strategy="llm", version="v1", instructions="Write docs."
)
SPEC = """\
openapi: 3.0.3
info: {title: Petstore, version: "1"}
paths:
  /pets:
    get: {responses: {"200": {description: OK}}}
    post: {responses: {"201": {description: Created}}}
"""


class Sequenced(FakeResponses):
    """Gives each answer in turn, repeating the last, and keeps what it was asked."""

    def __init__(self, *answers: str) -> None:
        super().__init__({})
        self.answers = answers
        self.seen: list[list[dict[str, str]]] = []

    def answer(self, messages: list[dict[str, str]]) -> str:
        self.seen.append(list(messages))
        return self.answers[min(len(self.seen), len(self.answers)) - 1]


def operation(**fields: object) -> dict[str, object]:
    basics = {"kind": "http", "signature": "s", "group": "g", "summary": "Summary"}
    return generated_operation(**(basics | fields))


def answer(*operations: dict[str, object]) -> str:
    return json.dumps(
        {"title": "Petstore", "overview_md": "", "operations": list(operations)}
    )


GET_PETS = operation(method="GET", path="/pets")
POST_PETS = operation(method="POST", path="/pets")


def generate(fake: FakeResponses) -> GenerationResult:
    return generate_for_bundle(
        strategy="llm",
        bundle=bundle_of("petstore.yaml", SPEC),
        adapter=OpenApiAdapter(),
        config=GenerationConfig(fake=fake),
        model=FAKE,
        prompt=PROMPT,
    )


def test_a_recorded_answer_cut_short_inside_an_operation_is_rejected() -> None:
    # Gemini wrote its reasoning into `source_path`, then closed the JSON early.
    fake = Sequenced(read_fixture("llm/truncated_page.json"))

    with pytest.raises(OutputValidationError, match="did not match GeneratedPage"):
        generate(fake)

    assert len(fake.seen) == 2


def test_a_page_missing_operations_is_retried_naming_them() -> None:
    fake = Sequenced(answer(GET_PETS), answer(GET_PETS, POST_PETS))

    result = generate(fake)

    assert [op.id for op in result.page.surface.operations] == [
        "GET /pets",
        "POST /pets",
    ]
    assert result.usage.calls == 2
    assert "left out 1 of 2 operations: POST /pets" in fake.seen[1][-1]["content"]


def test_a_page_still_missing_operations_after_the_retry_fails() -> None:
    fake = Sequenced(answer(GET_PETS))

    with pytest.raises(OutputValidationError, match="left out 1 of 2 .*POST /pets"):
        generate(fake)

    assert len(fake.seen) == 2


def test_a_split_input_is_checked_after_its_parts_are_merged() -> None:
    small = ModelSpec(name="Small", litellm_model="fake", max_input_tokens=300)
    overview = {"title": "API", "overview_md": "All."}
    fake = FakeResponses(
        {
            "Operations to summarize:": overview,
            "path=": json.loads(answer(GET_PETS)),
        }
    )

    with pytest.raises(OutputValidationError, match="left out 1 of 2"):
        generate_llm(
            source_files={"a/one.yaml": "a" * 1000, "b/two.yaml": "b" * 1000},
            language="openapi",
            model=small,
            prompt=PROMPT,
            config=GenerationConfig(fake=fake),
            expected=expected_operations(
                OpenApiAdapter(), bundle_of("petstore.yaml", SPEC)
            ),
        )


def test_input_the_parser_cannot_extract_is_not_checked() -> None:
    # The syntax is fine, so the `llm` strategy still runs.
    source = SPEC.replace("post: {", "post: {parameters: 5, ")
    bundle = bundle_of("a.yaml", source)
    OpenApiAdapter().check_syntax(bundle)

    assert expected_operations(OpenApiAdapter(), bundle) == []


def expect(kind: str, op_id: str) -> Operation:
    return Operation.model_validate(
        {
            "id": op_id,
            "kind": kind,
            "signature": op_id,
            "group_hint": "g",
            "params": [],
        }
    )


def named(*names: str) -> list[GeneratedOperation]:
    return [
        GeneratedOperation.model_validate(
            operation(kind="function", qualified_name=name)
        )
        for name in names
    ]


@pytest.mark.parametrize(
    ("expected", "found", "missing"),
    [
        pytest.param(
            [("class", "client.Client"), ("method", "client.Client.get")],
            ["acme.Client", "acme.Client.get"],
            [],
            id="another-module-path",
        ),
        pytest.param(
            [("function", "a.load"), ("function", "b.load")],
            ["a.load"],
            ["b.load"],
            id="same-name-in-two-modules",
        ),
        pytest.param(
            [("function", "a.load"), ("function", "b.load")],
            ["b.load", "x.load"],
            [],
            id="exact-ids-are-matched-first",
        ),
        pytest.param(
            [("method", "a.One.get"), ("method", "a.Two.get")],
            ["a.One.get"],
            ["a.Two.get"],
            id="same-method-on-two-classes",
        ),
        pytest.param(
            [("method", "a.C.size"), ("method", "a.C.size")],
            ["a.C.size"],
            [],
            id="property-getter-and-setter",
        ),
    ],
)
def test_python_operations_are_matched_by_name(
    expected: list[tuple[str, str]], found: list[str], missing: list[str]
) -> None:
    operations = [expect(kind, op_id) for kind, op_id in expected]

    assert missing_operations(operations, named(*found)) == missing


def test_http_paths_match_whatever_their_slashes() -> None:
    found = [GeneratedOperation.model_validate(operation(method="get", path="pets"))]

    assert missing_operations([expect("http", "GET /pets/")], found) == []


def test_a_correct_python_answer_is_complete() -> None:
    source = "def load(name):\n    return name\n\ndef _hidden():\n    pass\n"
    expected = expected_operations(PythonAdapter(), bundle_of("acme.py", source))

    assert missing_operations(expected, named("acme.load")) == []


def test_a_long_list_of_missing_operations_is_shortened() -> None:
    message = missing_message([f"GET /{i}" for i in range(25)], total=30)

    assert message.startswith("The answer left out 25 of 30 operations: GET /0, ")
    assert message.endswith("GET /19 and 5 more.")
