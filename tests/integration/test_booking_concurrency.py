import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models.booking import Booking
from app.services.bookings import SlotAlreadyBooked, create_booking

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_parallel_requests_cannot_book_same_slot() -> None:
    database_url = os.environ.get("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL must point to a PostgreSQL test database")

    engine = create_async_engine(database_url)
    async with engine.begin() as connection:
        await connection.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS btree_gist")
        await connection.run_sync(Base.metadata.create_all)
        await connection.run_sync(
            lambda sync_connection: sync_connection.exec_driver_sql(
                "TRUNCATE TABLE bookings"
            )
        )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    user_id, resource_id = uuid.uuid4(), uuid.uuid4()
    starts_at = datetime.now(UTC) + timedelta(days=1)

    async def attempt() -> str:
        async with factory() as session:
            try:
                await create_booking(
                    session,
                    user_id=user_id,
                    resource_id=resource_id,
                    starts_at=starts_at,
                    ends_at=starts_at + timedelta(hours=1),
                )
            except SlotAlreadyBooked:
                return "conflict"
            return "created"

    results = await asyncio.gather(*(attempt() for _ in range(2)))
    assert sorted(results) == ["conflict", "created"]

    async with factory() as session:
        from sqlalchemy import func, select

        count = await session.scalar(select(func.count()).select_from(Booking))
        assert count == 1
    await engine.dispose()
