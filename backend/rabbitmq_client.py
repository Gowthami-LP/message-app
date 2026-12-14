"""RabbitMQ connection and channel management."""

import asyncio
from weakref import WeakKeyDictionary

import aio_pika
from aio_pika.abc import AbstractRobustConnection

from backend.config import RABBITMQ_URL

connection: AbstractRobustConnection | None = None
_connections: WeakKeyDictionary[asyncio.AbstractEventLoop, AbstractRobustConnection] = (
    WeakKeyDictionary()
)


async def connect_rabbitmq() -> AbstractRobustConnection:
    """Establish a robust connection to RabbitMQ for the active event loop."""
    global connection
    if not RABBITMQ_URL:
        raise RuntimeError("RABBITMQ_URL is not configured")

    loop = asyncio.get_running_loop()
    loop_conn = _connections.get(loop)
    if loop_conn is None or loop_conn.is_closed:
        loop_conn = await aio_pika.connect_robust(
            RABBITMQ_URL,
            timeout=10,
        )
        _connections[loop] = loop_conn

    connection = loop_conn
    return loop_conn


async def get_rabbitmq_channel():
    """Create a channel with publisher confirmations."""
    current_connection = await connect_rabbitmq()
    channel = await current_connection.channel(
        publisher_confirms=True,
    )
    return channel


async def close_rabbitmq():
    """Close the RabbitMQ connection for the active event loop if open."""
    global connection
    loop = asyncio.get_running_loop()
    loop_conn = _connections.pop(loop, None)
    if loop_conn is not None and not loop_conn.is_closed:
        await loop_conn.close()
    if connection is loop_conn:
        connection = None
