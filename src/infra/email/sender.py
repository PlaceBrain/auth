import asyncio
import logging
from email.message import EmailMessage

import aiosmtplib

logger = logging.getLogger(__name__)


class EmailSender:
    def __init__(self, host: str, port: int, username: str, password: str, from_addr: str) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_addr = from_addr
        self._background_tasks: set[asyncio.Task[None]] = set()

    def send_otp_background(self, to_email: str, code: str, expire_minutes: int) -> None:
        task = asyncio.create_task(self._send_otp(to_email, code, expire_minutes))
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    async def _send_otp(self, to_email: str, code: str, expire_minutes: int) -> None:
        try:
            message = EmailMessage()
            message["From"] = self.from_addr
            message["To"] = to_email
            message["Subject"] = "PlaceBrain - Email Verification Code"
            message.set_content(
                f"Your verification code is: {code}\n\n"
                f"This code expires in {expire_minutes} minutes."
            )
            logger.info("Sending OTP email to %s", to_email)
            await aiosmtplib.send(
                message,
                hostname=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                use_tls=True,
            )
        except Exception:
            logger.exception("Failed to send OTP email to %s", to_email)
