import logging

import grpc
import jwt
from dishka import FromDishka
from dishka.integrations.grpcio import inject
from placebrain_contracts.auth_pb2 import (
    GetMeRequest,
    GetMeResponse,
    GetUserByEmailRequest,
    GetUserByEmailResponse,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    LogoutResponse,
    RefreshTokensRequest,
    RefreshTokensResponse,
    RegisterRequest,
    RegisterResponse,
    SendOtpRequest,
    SendOtpResponse,
    ValidateTokenRequest,
    ValidateTokenResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from placebrain_contracts.auth_pb2_grpc import AuthServiceServicer

from src.services.auth import AuthService
from src.services.otp import OtpService

logger = logging.getLogger(__name__)


class AuthHandler(AuthServiceServicer):
    @inject
    async def Register(  # type: ignore[override]
        self,
        request: RegisterRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> RegisterResponse:
        logger.info("Register called for email: %s", request.email)
        try:
            user_id = await auth_service.register(request.username, request.email, request.password)
            return RegisterResponse(user_id=user_id)
        except ValueError as e:
            msg = str(e)
            if "already" in msg.lower():
                await context.abort(grpc.StatusCode.ALREADY_EXISTS, msg)
            raise

    @inject
    async def Login(  # type: ignore[override]
        self,
        request: LoginRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> LoginResponse:
        logger.info("Login called for email: %s", request.email)
        try:
            access_token, refresh_token = await auth_service.login(request.email, request.password)
            return LoginResponse(access_token=access_token, refresh_token=refresh_token)
        except PermissionError:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Email not verified")
            raise
        except ValueError:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid email or password")
            raise

    @inject
    async def RefreshTokens(  # type: ignore[override]
        self,
        request: RefreshTokensRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> RefreshTokensResponse:
        logger.info("RefreshTokens called")
        try:
            access_token, refresh_token = await auth_service.refresh_tokens(request.refresh_token)
            return RefreshTokensResponse(access_token=access_token, refresh_token=refresh_token)
        except ValueError as e:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, str(e))
            raise

    @inject
    async def Logout(  # type: ignore[override]
        self,
        request: LogoutRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> LogoutResponse:
        logger.info("Logout called")
        success = await auth_service.logout(request.refresh_token)
        return LogoutResponse(success=success)

    @inject
    async def GetMe(  # type: ignore[override]
        self,
        request: GetMeRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> GetMeResponse:
        logger.info("GetMe called for user_id: %s", request.user_id)
        try:
            user = await auth_service.get_me(request.user_id)
            return GetMeResponse(
                user_id=str(user.id),
                username=user.username,
                email=user.email,
                is_verified=user.is_verified,
            )
        except ValueError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "User not found")
            raise

    @inject
    async def GetUserByEmail(  # type: ignore[override]
        self,
        request: GetUserByEmailRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> GetUserByEmailResponse:
        logger.info("GetUserByEmail called for email: %s", request.email)
        try:
            user = await auth_service.get_user_by_email(request.email)
            return GetUserByEmailResponse(
                user_id=str(user.id),
                username=user.username,
                email=user.email,
            )
        except ValueError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "User not found")
            raise

    @inject
    async def ValidateToken(  # type: ignore[override]
        self,
        request: ValidateTokenRequest,
        context: grpc.aio.ServicerContext,
        auth_service: FromDishka[AuthService],
    ) -> ValidateTokenResponse:
        logger.info("ValidateToken called")
        try:
            claims = await auth_service.validate_token(request.access_token)
            return ValidateTokenResponse(
                valid=True,
                user_id=claims["sub"],
                email=claims["email"],
                username=claims["username"],
            )
        except jwt.InvalidTokenError:
            return ValidateTokenResponse(valid=False, user_id="", email="", username="")

    @inject
    async def SendOtp(  # type: ignore[override]
        self,
        request: SendOtpRequest,
        context: grpc.aio.ServicerContext,
        otp_service: FromDishka[OtpService],
    ) -> SendOtpResponse:
        logger.info("SendOtp called for email: %s", request.email)
        try:
            await otp_service.send_otp(request.email)
            return SendOtpResponse(success=True)
        except ValueError as e:
            msg = str(e)
            if "not found" in msg.lower():
                await context.abort(grpc.StatusCode.NOT_FOUND, msg)
            elif "already verified" in msg.lower():
                await context.abort(grpc.StatusCode.ALREADY_EXISTS, msg)
            elif "wait" in msg.lower():
                await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, msg)
            raise

    @inject
    async def VerifyOtp(  # type: ignore[override]
        self,
        request: VerifyOtpRequest,
        context: grpc.aio.ServicerContext,
        otp_service: FromDishka[OtpService],
    ) -> VerifyOtpResponse:
        logger.info("VerifyOtp called for email: %s", request.email)
        try:
            await otp_service.verify_otp(request.email, request.code)
            return VerifyOtpResponse(success=True)
        except ValueError as e:
            msg = str(e)
            if "too many" in msg.lower():
                await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, msg)
            elif "invalid" in msg.lower() or "no active" in msg.lower():
                await context.abort(grpc.StatusCode.INVALID_ARGUMENT, msg)
            raise
