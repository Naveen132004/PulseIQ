"""A page that leaves early is normal, so it must not raise an error."""

import asyncio

from starlette.websockets import WebSocketDisconnect

from app.api.v1.devices import live_socket


class LeavingSocket:
    """Behaves like a real connection that the other side has already closed."""

    def __init__(self) -> None:
        self.headers: dict[str, str] = {}

    async def accept(self) -> None: ...

    async def receive_text(self) -> str:
        raise WebSocketDisconnect(1005)

    async def close(self, code: int = 1000) -> None:
        raise WebSocketDisconnect(1006)


def test_leaving_before_logging_in_is_not_an_error():
    asyncio.run(live_socket(LeavingSocket()))  # type: ignore[arg-type]
