"""Transition table as data. Unknown (state, event) pairs fail explicitly."""

from collections.abc import Mapping


class InvalidTransition(Exception):
    def __init__(self, state: str, event: str) -> None:
        super().__init__(f"event {event!r} not allowed from state {state!r}")
        self.state = state
        self.event = event


class StateMachine:
    def __init__(self, transitions: Mapping[tuple[str, str], str]) -> None:
        self._transitions = dict(transitions)

    def next_state(self, state: str, event: str) -> str:
        try:
            return self._transitions[(state, event)]
        except KeyError:
            raise InvalidTransition(state, event) from None

    def can(self, state: str, event: str) -> bool:
        return (state, event) in self._transitions
