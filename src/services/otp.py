import logging
import secrets
from datetime import UTC, datetime, timedelta

from src.core.config import OtpConfig
from src.core.exceptions import (
    AlreadyExistsError,
    CooldownError,
    InvalidCodeError,
    MaxAttemptsExceededError,
    NotFoundError,
)
from src.core.security import hash_password, verify_password
from src.infra.db.uow import UnitOfWork
from src.infra.email import EmailSender

logger = logging.getLogger(__name__)


class OtpService:
    def __init__(self, uow: UnitOfWork, email_sender: EmailSender, otp_config: OtpConfig) -> None:
        self.uow = uow
        self.email_sender = email_sender
        self.otp_config = otp_config

    async def send_otp(self, email: str) -> None:
        code = f"{secrets.randbelow(1000000):06d}"
        now = datetime.now(UTC)

        user = await self.uow.user_repository.get_one_or_none(email=email)
        if not user:
            raise NotFoundError("User not found")
        if user.is_verified:
            raise AlreadyExistsError("Email already verified")

        latest = await self.uow.otp_request_repository.get_latest_by_email(email)
        if latest:
            elapsed = (now - latest.created_at).total_seconds()
            if elapsed < self.otp_config.resend_cooldown_seconds:
                raise CooldownError("Please wait before requesting a new code")

        await self.uow.otp_request_repository.invalidate_all_for_email(email)
        await self.uow.otp_request_repository.create(
            email=email,
            code_hash=await hash_password(code),
            expires_at=now + timedelta(minutes=self.otp_config.expire_minutes),
            created_at=now,
        )

        self.email_sender.send_otp_background(email, code, self.otp_config.expire_minutes)

    async def verify_otp(self, email: str, code: str) -> None:
        otp = await self.uow.otp_request_repository.get_active_by_email(email)
        if not otp:
            raise InvalidCodeError("No active verification code")

        if otp.attempts >= self.otp_config.max_attempts:
            raise MaxAttemptsExceededError("Too many attempts")

        await self.uow.otp_request_repository.update(otp.id, attempts=otp.attempts + 1)

        if not await verify_password(code, otp.code_hash):
            raise InvalidCodeError("Invalid verification code")

        await self.uow.otp_request_repository.update(otp.id, is_used=True)

        user = await self.uow.user_repository.get_one_or_none(email=email)
        if not user:
            raise NotFoundError("User not found")
        await self.uow.user_repository.update(user.id, is_verified=True)
