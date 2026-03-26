import logging
from datetime import UTC, datetime, timedelta

from src.core.config import JWTConfig
from src.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from src.infra.db.models import User
from src.infra.db.uow import UnitOfWork

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, uow: UnitOfWork, jwt_config: JWTConfig) -> None:
        self.uow = uow
        self.jwt_config = jwt_config

    async def register(self, username: str, email: str, password: str) -> str:
        async with self.uow:
            existing = await self.uow.user_repository.get_one_or_none(email=email)
            if existing:
                raise ValueError("Email already registered")

            existing_username = await self.uow.user_repository.get_one_or_none(username=username)
            if existing_username:
                raise ValueError("Username already taken")

            hashed = hash_password(password)
            user = await self.uow.user_repository.create(
                username=username,
                email=email,
                password=hashed,
            )
            return str(user.id)

    async def login(self, email: str, password: str) -> tuple[str, str]:
        async with self.uow:
            user = await self.uow.user_repository.get_one_or_none(email=email)
            if not user or not verify_password(password, user.password):
                raise ValueError("Invalid email or password")

            if not user.is_verified:
                raise PermissionError("Email not verified")

            access_token = create_access_token(
                str(user.id), user.email, user.username, self.jwt_config
            )
            refresh_token = create_refresh_token()

            expires_at = datetime.now(UTC) + timedelta(
                days=self.jwt_config.refresh_token_expire_days
            )
            await self.uow.refresh_token_repository.create(
                token=refresh_token,
                user_id=user.id,
                expires_at=expires_at,
            )
            return access_token, refresh_token

    async def refresh_tokens(self, refresh_token: str) -> tuple[str, str]:
        async with self.uow:
            token_record = await self.uow.refresh_token_repository.get_by_token(refresh_token)
            if not token_record:
                raise ValueError("Invalid refresh token")
            if token_record.is_revoked:
                raise ValueError("Refresh token has been revoked")
            if token_record.expires_at < datetime.now(UTC):
                raise ValueError("Refresh token has expired")

            await self.uow.refresh_token_repository.update(token_record.id, is_revoked=True)

            user = await self.uow.user_repository.get_by_id(token_record.user_id)
            if not user:
                raise ValueError("User not found")

            new_access_token = create_access_token(
                str(user.id), user.email, user.username, self.jwt_config
            )
            new_refresh_token = create_refresh_token()

            expires_at = datetime.now(UTC) + timedelta(
                days=self.jwt_config.refresh_token_expire_days
            )
            await self.uow.refresh_token_repository.create(
                token=new_refresh_token,
                user_id=user.id,
                expires_at=expires_at,
            )
            return new_access_token, new_refresh_token

    async def logout(self, refresh_token: str) -> bool:
        async with self.uow:
            token_record = await self.uow.refresh_token_repository.get_by_token(refresh_token)
            if not token_record:
                return False
            await self.uow.refresh_token_repository.update(token_record.id, is_revoked=True)
            return True

    async def get_me(self, user_id: str) -> User:
        async with self.uow:
            from uuid import UUID

            user = await self.uow.user_repository.get_by_id(UUID(user_id))
            if not user:
                raise ValueError("User not found")
            return user

    async def get_user_by_email(self, email: str) -> User:
        async with self.uow:
            user = await self.uow.user_repository.get_one_or_none(email=email)
            if not user:
                raise ValueError("User not found")
            return user

    async def validate_token(self, access_token: str) -> dict:
        return decode_access_token(access_token, self.jwt_config)
