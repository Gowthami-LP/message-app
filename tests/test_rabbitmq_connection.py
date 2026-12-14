"""Integration test for the RabbitMQ connection lifecycle."""

import pytest

from backend.rabbitmq_client import close_rabbitmq, connect_rabbitmq


@pytest.mark.asyncio
async def test_rabbitmq_connection():
    """Verify RabbitMQ connects and closes cleanly."""
    connection = await connect_rabbitmq()
    assert connection is not None
    assert not connection.is_closed
    await close_rabbitmq()
