"""Checking that an `llm` page has every operation in the source (SPEC §5).

A model can stop early and still return valid JSON, so the page's operations
are compared with the parser's. The parser supplies only this checklist:
the page's structure and prose still come from the LLM. Plain-free.
"""

import logging
from collections.abc import Sequence

from opentelemetry import trace

from d2u.generation.convert import base_operation_id, normalize_path
from d2u.schemas.docpage import Operation
from d2u.schemas.generated import GeneratedOperation
from d2u.sources.adapters.base import LanguageAdapter
from d2u.sources.bundle import SourceBundle
from d2u.sources.exceptions import InputError

logger = logging.getLogger(__name__)
MAX_NAMED_OPERATIONS = 20


def expected_operations(
    adapter: LanguageAdapter, bundle: SourceBundle
) -> list[Operation]:
    """The operations the parser finds, or none when it can't extract them.

    The parser is stricter than the `llm` strategy's syntax check, so input it
    rejects is still generated, without a completeness check.
    """
    try:
        return adapter.extract(bundle).operations
    except InputError as exc:
        logger.warning("Completeness is not checked: %s", exc.message)
        trace.get_current_span().add_event(
            "completeness.skipped", {"docs.reason": exc.message}
        )
        return []


def missing_operations(
    expected: Sequence[Operation], found: Sequence[GeneratedOperation]
) -> list[str]:
    """The IDs of expected operations that `found` lacks, in source order.

    HTTP operations match on method and path. Python operations match on
    their full name first, then on the name without its module path, because
    a model may reasonably root a package differently from the parser.
    """
    unmatched = [base_operation_id(op) for op in found]
    # A property's getter and setter, or a function's overloads, share an ID.
    wanted = {_expected_id(op): op for op in expected}

    not_exact: list[str] = []
    for op_id in wanted:
        if op_id in unmatched:
            unmatched.remove(op_id)
        else:
            not_exact.append(op_id)

    missing: list[str] = []
    for op_id in not_exact:
        op = wanted[op_id]
        match = None
        if op.kind != "http":
            # A method is only recognizable together with its class.
            parts = 2 if op.kind == "method" else 1
            match = next(
                (
                    other
                    for other in unmatched
                    if _last_names(other, parts) == _last_names(op_id, parts)
                ),
                None,
            )
        if match is None:
            missing.append(op_id)
        else:
            unmatched.remove(match)
    return missing


def missing_message(missing: Sequence[str], *, total: int) -> str:
    """What is missing, for the retry and for the user; long lists are cut."""
    names = ", ".join(missing[:MAX_NAMED_OPERATIONS])
    more = len(missing) - MAX_NAMED_OPERATIONS
    if more > 0:
        names = f"{names} and {more} more"
    return f"The answer left out {len(missing)} of {total} operations: {names}."


def completeness_problem(
    expected: Sequence[Operation], found: Sequence[GeneratedOperation]
) -> str | None:
    """A message naming the missing operations, or None when there are none."""
    missing = missing_operations(expected, found)
    if not missing:
        return None
    total = len({_expected_id(op) for op in expected})
    return missing_message(missing, total=total)


def _expected_id(op: Operation) -> str:
    if op.kind != "http":
        return op.id
    method, _, path = op.id.partition(" ")
    return f"{method} {normalize_path(path)}"


def _last_names(name: str, count: int) -> list[str]:
    return name.split(".")[-count:]
