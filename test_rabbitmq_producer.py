import asyncio

from backend.rabbitmq_client import close_rabbitmq
from backend.rabbitmq_producer import publish_user_registered


async def main():
    try:
        event = await publish_user_registered(
            user_id="test-user-001",
            username="RabbitTest",
        )
        print("Published event:")
        print(event)
    finally:
        await close_rabbitmq()


if __name__ == "__main__":
    asyncio.run(main())
