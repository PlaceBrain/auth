from dishka import Provider, Scope, provide

from src.core.config import Settings
from src.infra.db.uow import UnitOfWork
from src.services.auth import AuthService


class AuthProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def provide_auth_service(self, uow: UnitOfWork, settings: Settings) -> AuthService:
        return AuthService(uow, settings.jwt)
