"""SSE 구독 레지스트리와 스트림. 명세 §3.5, §11."""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator

from app.core import settings as business

logger = logging.getLogger("app.sse")

_subscribers: dict[str, set[asyncio.Queue]] = {}
_CLOSE = object()


def reset_subscribers() -> None:
    _subscribers.clear()


def subscribe(channel: str) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue(maxsize=business.SSE_QUEUE_SIZE)
    _subscribers.setdefault(channel, set()).add(queue)
    return queue


def unsubscribe(channel: str, queue: asyncio.Queue) -> None:
    queues = _subscribers.get(channel)
    if queues is None:
        return
    queues.discard(queue)
    if not queues:
        _subscribers.pop(channel, None)


def subscriber_count(channel: str) -> int:
    return len(_subscribers.get(channel, ()))


def _format(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def publish_event(channel: str, event: str, data: dict) -> None:
    """채널의 모든 구독자 큐에 넣는다. 큐가 가득 차면 그 구독만 종료한다."""
    message = _format(event, data)
    for queue in list(_subscribers.get(channel, ())):
        try:
            queue.put_nowait(message)
        except asyncio.QueueFull:
            unsubscribe(channel, queue)
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
            queue.put_nowait(_CLOSE)


async def send_events(events: list[tuple]) -> None:
    """커밋이 끝난 뒤 이벤트를 보낸다. 실패해도 이벤트 이름만 로그에 남기고 삼킨다."""
    for channel, event, data in events:
        try:
            await publish_event(channel, event, data)
        except Exception:
            logger.warning("sse publish failed: event=%s", event)


def schedule_changed(
    household_id: int,
    support_request_id: int | None,
    schedule_ids: list[int],
    date_from,
    date_to,
    change: str,
) -> list[tuple]:
    """SCHEDULE_CHANGED는 관제와 해당 가구 두 채널에 모두 보낸다."""
    data = {
        "household_id": household_id,
        "support_request_id": support_request_id,
        "schedule_ids": list(schedule_ids),
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "change": change,
    }
    return [
        ("admin", "SCHEDULE_CHANGED", data),
        (f"household:{household_id}", "SCHEDULE_CHANGED", data),
    ]


def sos_resolved(household_id: int, log_id: int) -> list[tuple]:
    data = {"household_id": household_id, "log_id": log_id}
    return [("admin", "SOS_RESOLVED", data), (f"household:{household_id}", "SOS_RESOLVED", data)]


def emergency_sos(log_id: int, household_id: int, masked_name: str, dong_name: str) -> list[tuple]:
    data = {"log_id": log_id, "household_id": household_id, "masked_name": masked_name, "dong_name": dong_name}
    return [("admin", "EMERGENCY_SOS", data)]


async def stream(channel: str, token_exp: int, is_disconnected=None) -> AsyncIterator[str]:
    """text/event-stream 본문. heartbeat 15초, JWT 만료·큐 포화·연결 종료 때 끝낸다."""
    queue = subscribe(channel)
    try:
        yield ": connected\n\n"
        while True:
            remaining = token_exp - time.time()
            if remaining <= 0:
                return
            if is_disconnected is not None and await is_disconnected():
                return
            wait_seconds = min(business.SSE_HEARTBEAT_SECONDS, remaining)
            try:
                message = await asyncio.wait_for(queue.get(), timeout=wait_seconds)
            except asyncio.TimeoutError:
                yield ": heartbeat\n\n"
                continue
            if message is _CLOSE:
                return
            yield message
    finally:
        unsubscribe(channel, queue)
