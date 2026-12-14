"""In-process event bus (Observer).

Publishers announce facts in the past tense and know nothing about listeners.
A failing listener is logged and never breaks the publisher or other listeners.
"""

import logging
from collections import defaultdict
from collections.abc import Callable

logger = logging.getLogger(__name__)

Handler = Callable[[object], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: type, handler: Handler) -> None:
        if handler not in self._handlers[event_type]:
            self._handlers[event_type].append(handler)

    def publish(self, event: object) -> None:
        for handler in list(self._handlers[type(event)]):
            try:
                handler(event)
            except Exception:
                logger.exception("event handler failed", extra={"handler": handler.__name__})

    def clear(self) -> None:
        self._handlers.clear()


bus = EventBus()
