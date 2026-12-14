"""Background worker for RabbitMQ registration events."""

import asyncio
import json
import logging
from datetime import UTC, datetime

from aio_pika.abc import AbstractIncomingMessage
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

from backend.config import MONGO_DB, MONGO_URI
from backend.rabbitmq_client import close_rabbitmq, connect_rabbitmq
from backend.rabbitmq_producer import declare_event_infrastructure

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=4000)
database = mongo_client[MONGO_DB]
audit_collection = database["audit_events"]


async def handle_message(message: AbstractIncomingMessage):
    """Persist a registration event in MongoDB and acknowledge it."""
    async with message.process(requeue=False):
        payload = json.loads(message.body.decode("utf-8"))
        event_id = payload["event_id"]

        audit_doc = {
            "event_id": event_id,
            "event_type": payload.get("event_type", "user.registered"),
            "user_id": payload.get("user_id"),
            "username": payload.get("username"),
            "occurred_at": payload.get("occurred_at"),
            "processed_at": datetime.now(UTC),
        }

        try:
            audit_collection.insert_one(audit_doc)
            logger.info("Recorded audit event %s", event_id)
        except DuplicateKeyError:
            logger.info("Duplicate event %s ignored", event_id)


async def main():
    """Start the RabbitMQ worker and consume registration events."""
    # Unique event ID prevents duplicate audit records.
    audit_collection.create_index("event_id", unique=True)

    connection = await connect_rabbitmq()
    try:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        _, queue = await declare_event_infrastructure(channel)
        await queue.consume(handle_message)
        logger.info("RabbitMQ worker listening on queue %s", queue.name)
        await asyncio.Future()
    finally:
        await close_rabbitmq()
        mongo_client.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("RabbitMQ worker stopped")
