import logging

import grpc
import jwt
from dishka import FromDishka
from dishka.integrations.grpcio import inject
from placebrain_contracts import auth_pb2 as auth_pb
from placebrain_contracts.auth_pb2_grpc import AuthServiceServicer

from src.core.exceptions import (
    AlreadyExistsError,
    CooldownError,
    EmailNotVerifiedError,
    InvalidCodeError,
    InvalidCredentialsError,
    MaxAttemptsExceededError,
    NotFoundError,
)
from src.services.auth import AuthService
from src.services.otp import OtpService

logger = logging.getLogger(__name__)


class AuthHandler(AuthServiceServicer):
    @inject
    async def Register(  # type: ignore[override]
        self,
        request: auth_pb.RegisterRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> auth_pb.RegisterResponse:
        logger.info("Register called for email: %s", request.email)
        try:
            user_id = await auth_service.register(request.username, request.email, request.password)
            return auth_pb.RegisterResponse(user_id=user_id)
        except AlreadyExistsError as e:
            await context.abort(grpc.StatusCode.ALREADY_EXISTS, str(e))
            raise

    @inject
    async def Login(  # type: ignore[override]
        self,
        request: auth_pb.LoginRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> auth_pb.LoginResponse:
        logger.info("Login called for email: %s", request.email)
        try:
            access_token, refresh_token = await auth_service.login(request.email, request.password)
            return auth_pb.LoginResponse(access_token=access_token, refresh_token=refresh_token)
        except EmailNotVerifiedError:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Email not verified")
            raise
        except InvalidCredentialsError:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid email or password")
            raise

    @inject
    async def RefreshTokens(  # type: ignore[override]
        self,
        request: auth_pb.RefreshTokensRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> auth_pb.RefreshTokensResponse:
        logger.info("RefreshTokens called")
        try:
            access_token, refresh_token = await auth_service.refresh_tokens(request.refresh_token)
            return auth_pb.RefreshTokensResponse(
                access_token=access_token, refresh_token=refresh_token
            )
        except InvalidCredentialsError as e:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, str(e))
            raise

    @inject
    async def Logout(  # type: ignore[override]
        self,
        request: auth_pb.LogoutRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> auth_pb.LogoutResponse:
        logger.info("Logout called")
        success = await auth_service.logout(request.refresh_token)
        return auth_pb.LogoutResponse(success=success)

    @inject
    async def GetMe(  # type: ignore[override]
        self,
        request: auth_pb.GetMeRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> auth_pb.GetMeResponse:
        logger.info("GetMe called for user_id: %s", request.user_id)
        try:
            user = await auth_service.get_me(request.user_id)
            return auth_pb.GetMeResponse(
                user_id=str(user.id),
                username=user.username,
                email=user.email,
                is_verified=user.is_verified,
            )
        except NotFoundError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "User not found")
            raise
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid user ID format")
            raise

    @inject
    async def GetUserByEmail(  # type: ignore[override]
        self,
        request: auth_pb.GetUserByEmailRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> auth_pb.GetUserByEmailResponse:
        logger.info("GetUserByEmail called for email: %s", request.email)
        try:
            user = await auth_service.get_user_by_email(request.email)
            return auth_pb.GetUserByEmailResponse(
                user_id=str(user.id),
                username=user.username,
                email=user.email,
            )
        except NotFoundError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "User not found")
            raise

    @inject
    async def ValidateToken(  # type: ignore[override]
        self,
        request: auth_pb.ValidateTokenRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> auth_pb.ValidateTokenResponse:
        logger.info("ValidateToken called")
        try:
            claims = await auth_service.validate_token(request.access_token)
            return auth_pb.ValidateTokenResponse(
                valid=True,
                user_id=claims.sub,
                email=claims.email,
                username=claims.username,
            )
        except jwt.InvalidTokenError:
            return auth_pb.ValidateTokenResponse(valid=False, user_id="", email="", username="")

    @inject
    async def SendOtp(  # type: ignore[override]
        self,
        request: auth_pb.SendOtpRequest,
        context: grpc.aio.ServicerContext,
        otp_service: FromDishka[OtpService],
    ) -> auth_pb.SendOtpResponse:
        logger.info("SendOtp called for email: %s", request.email)
        try:
            await otp_service.send_otp(request.email)
            return auth_pb.SendOtpResponse(success=True)
        except NotFoundError as e:
            await context.abort(grpc.StatusCode.NOT_FOUND, str(e))
            raise
        except AlreadyExistsError as e:
            await context.abort(grpc.StatusCode.ALREADY_EXISTS, str(e))
            raise
        except CooldownError as e:
            await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, str(e))
            raise

    @inject
    async def VerifyOtp(  # type: ignore[override]
        self,
        request: auth_pb.VerifyOtpRequest,
        context: grpc.aio.ServicerContext,
        otp_service: FromDishka[OtpService],
    ) -> auth_pb.VerifyOtpResponse:
        logger.info("VerifyOtp called for email: %s", request.email)
        try:
            await otp_service.verify_otp(request.email, request.code)
            return auth_pb.VerifyOtpResponse(success=True)
        except MaxAttemptsExceededError as e:
            await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, str(e))
            raise
        except InvalidCodeError as e:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(e))
            raise
