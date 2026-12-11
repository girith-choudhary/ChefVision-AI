import json
import logging
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)
_connection: Any | None = None
_channel: Any | None = None
_exchange: Any | None = None
_consumer_task: Any | None = None


async def connect() -> tuple[Any | None, Any | None]:
    global _connection, _channel, _exchange
    if _exchange is not None:
        return _channel, _exchange
    try:
        import aio_pika

        _connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        _channel = await _connection.channel()
        await _channel.set_qos(prefetch_count=10)
        _exchange = await _channel.declare_exchange(
            settings.agents_rabbit_exchange,
            aio_pika.ExchangeType.TOPIC,
            durable=True,
        )
        logger.info("Connected to RabbitMQ")
        return _channel, _exchange
    except Exception as exc:
        logger.warning("RabbitMQ unavailable: %s", exc)
        return None, None


async def publish(event_type: str, payload: dict) -> None:
    import aio_pika

    _channel, exchange = await connect()
    if exchange is None:
        raise RuntimeError("RabbitMQ is unavailable")

    message = aio_pika.Message(
        body=json.dumps(
            {"event_type": event_type, "payload": payload},
            default=str,
        ).encode(),
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
    )
    await exchange.publish(message, routing_key=event_type)


async def _handle_message(message: Any) -> None:
    from app.services.agents import service
    from app.core.db import SessionLocal

    async with message.process(requeue=True), SessionLocal() as session:
        body = json.loads(message.body)
        event_type = body["event_type"]
        payload = body.get("payload", {})
        subscriptions = None
    matches = await service.list_event_agents(session, event_type)
    for definition, _, _ in matches:
        await service.trigger_agent(
            session,
            definition.name,
            restaurant_id=payload.get("restaurant_id"),
            payload=payload,
            trigger_type="event",
            trigger_name=event_type,
        )


async def start_consumer() -> None:
    global _consumer_task
    if _consumer_task is not None:
        return

    import asyncio

    import aio_pika

    channel, exchange = await connect()
    if channel is None or exchange is None:
        return

    queue = await channel.declare_queue("agents.events", durable=True)
    await queue.bind(exchange, routing_key="#")

    async def consume() -> None:
        logger.info("Starting RabbitMQ agent event consumer")
        async with queue.iterator() as queue_iterator:
            async for message in queue_iterator:
                await _handle_message(message)

    _consumer_task = asyncio.create_task(consume(), name="agents-rabbit-consumer")


async def stop_consumer() -> None:
    global _consumer_task, _channel, _exchange, _connection
    if _consumer_task is not None:
        _consumer_task.cancel()
        try:
            await _consumer_task
        except Exception:
            pass
        _consumer_task = None
    if _channel is not None:
        await _channel.close()
    if _connection is not None:
        await _connection.close()
    _channel = None
    _exchange = None
    _connection = None
