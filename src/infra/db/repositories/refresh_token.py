from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.types import IDType
from src.infra.db.models.refresh_token import RefreshToken

from .base import BaseRepository


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    def __init__(self, session: AsyncSession):
        super().__init__(RefreshToken, session)

    async def get_by_token(self, token: str) -> RefreshToken | None:
        return await self.get_one_or_none(token=token)

    async def revoke_all_for_user(self, user_id: IDType) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.is_revoked.is_(False))
            .values(is_revoked=True)
        )
        await self.session.flush()
