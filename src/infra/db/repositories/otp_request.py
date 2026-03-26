from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.infra.db.models.otp_request import OtpRequest

from .base import BaseRepository


class OtpRequestRepository(BaseRepository[OtpRequest]):
    def __init__(self, session: AsyncSession):
        super().__init__(OtpRequest, session)

    async def get_active_by_email(self, email: str) -> OtpRequest | None:
        results = await self.find(
            filters=[
                OtpRequest.email == email,
                OtpRequest.is_used.is_(False),
                OtpRequest.expires_at > datetime.now(UTC),
            ],
            order_by=OtpRequest.created_at.desc(),
            limit=1,
        )
        return results[0] if results else None

    async def get_latest_by_email(self, email: str) -> OtpRequest | None:
        results = await self.find(
            filters=[OtpRequest.email == email],
            order_by=OtpRequest.created_at.desc(),
            limit=1,
        )
        return results[0] if results else None

    async def invalidate_all_for_email(self, email: str) -> None:
        await self.session.execute(
            update(OtpRequest)
            .where(OtpRequest.email == email, OtpRequest.is_used.is_(False))
            .values(is_used=True)
        )
        await self.session.flush()
