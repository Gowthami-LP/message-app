"""Publish application events to RabbitMQ."""

import json
import logging
from datetime import UTC, datetime
from uuid import uuid4

import aio_pika

from backend.rabbitmq_client import get_rabbitmq_channel

logger = logging.getLogger(__name__)

EXCHANGE_NAME = "app_events"
QUEUE_NAME = "user_events"
ROUTING_KEY = "user.registered"

DLX_NAME = "app_events_dlx"
DLQ_NAME = "user_events_dlq"
DLQ_ROUTING_KEY = "user.registered.failed"


async def declare_event_infrastructure(channel):
    """Declare main and dead-letter infrastructure."""
    exchange = await channel.declare_exchange(
        EXCHANGE_NAME,
        aio_pika.ExchangeType.DIRECT,
        durable=True,
    )
    dlx = await channel.declare_exchange(
        DLX_NAME,
        aio_pika.ExchangeType.DIRECT,
        durable=True,
    )
    dlq = await channel.declare_queue(
        DLQ_NAME,
        durable=True,
    )
    await dlq.bind(
        dlx,
        routing_key=DLQ_ROUTING_KEY,
    )
    queue = await channel.declare_queue(
        QUEUE_NAME,
        durable=True,
        arguments={
            "x-dead-letter-exchange": DLX_NAME,
            "x-dead-letter-routing-key": DLQ_ROUTING_KEY,
        },
    )
    await queue.bind(
        exchange,
        routing_key=ROUTING_KEY,
    )
    return exchange, queue


async def publish_user_registered(user_id: str, username: str) -> str:
    """Publish a persistent user registration event to RabbitMQ."""
    event_id = str(uuid4())
    payload = {
        "event_id": event_id,
        "event_type": ROUTING_KEY,
        "user_id": user_id,
        "username": username,
        "occurred_at": datetime.now(UTC).isoformat(),
    }
    message = aio_pika.Message(
        body=json.dumps(payload).encode("utf-8"),
        content_type="application/json",
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        message_id=event_id,
    )

    channel = await get_rabbitmq_channel()
    try:
        exchange, _ = await declare_event_infrastructure(channel)
        await exchange.publish(message, routing_key=ROUTING_KEY)
        logger.info("Published user.registered event %s for %s", event_id, username)
        return event_id
    finally:
        await channel.close()
