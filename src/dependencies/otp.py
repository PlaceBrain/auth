from dishka import Provider, Scope, provide

from src.core.config import Settings
from src.infra.db.uow import UnitOfWork
from src.infra.email import EmailSender
from src.services.otp import OtpService


class OtpProvider(Provider):
    @provide(scope=Scope.APP)
    def provide_email_sender(self, settings: Settings) -> EmailSender:
        return EmailSender(
            host=settings.smtp.host,
            port=settings.smtp.port,
            username=settings.smtp.username,
            password=settings.smtp.password,
            from_addr=settings.smtp.from_addr,
        )

    @provide(scope=Scope.REQUEST)
    def provide_otp_service(
        self, uow: UnitOfWork, email_sender: EmailSender, settings: Settings
    ) -> OtpService:
        return OtpService(uow, email_sender, settings.otp)
