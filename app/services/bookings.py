import uuid
from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import Booking, BookingStatus


class SlotAlreadyBooked(Exception):
    """The requested resource has an overlapping confirmed booking."""


async def create_booking(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    resource_id: uuid.UUID,
    starts_at: datetime,
    ends_at: datetime,
) -> Booking:
    if starts_at.utcoffset() is None or ends_at.utcoffset() is None:
        raise ValueError("Booking timestamps must include a timezone")
    if starts_at >= ends_at:
        raise ValueError("starts_at must be earlier than ends_at")

    booking = Booking(
        user_id=user_id,
        resource_id=resource_id,
        starts_at=starts_at,
        ends_at=ends_at,
        status=BookingStatus.CONFIRMED,
    )
    session.add(booking)
    try:
        await session.flush()
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == (
            "exclude_overlapping_confirmed_bookings"
        ):
            raise SlotAlreadyBooked from exc
        raise
    return booking
