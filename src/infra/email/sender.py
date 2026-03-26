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

    async def send_otp(self, to_email: str, code: str) -> None:
        message = EmailMessage()
        message["From"] = self.from_addr
        message["To"] = to_email
        message["Subject"] = "PlaceBrain - Email Verification Code"
        message.set_content(f"Your verification code is: {code}\n\nThis code expires in 5 minutes.")
        logger.info("Sending OTP email to %s", to_email)
        await aiosmtplib.send(
            message,
            hostname=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            use_tls=True,
        )
