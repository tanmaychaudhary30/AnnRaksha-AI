from collections.abc import MutableMapping
from typing import Any


CASE_STATE_KEY = "annraksha_cases"


def get_cases(state: MutableMapping[str, Any]) -> list[dict[str, Any]]:
    cases = state.get(CASE_STATE_KEY)
    if cases is None:
        cases = []
        state[CASE_STATE_KEY] = cases
    return cases


def add_case(
    state: MutableMapping[str, Any],
    case: dict[str, Any],
) -> None:
    get_cases(state).insert(0, case)
