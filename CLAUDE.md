# Auth Service

- **Port:** 50051
- **DB:** placebrain_auth (PostgreSQL)
- **JWT:** HS256, access 15 min, refresh 30 days
- **No Kafka dependency** — does not publish or consume events

## Structure

```
src/
├── main.py                      # gRPC server, DI container (Dishka)
├── core/
│   ├── config.py                # Pydantic Settings (App, JWT, SMTP, OTP, Postgres)
│   ├── dto.py                   # TokenClaims, UserDTO — dataclasses for passing between layers
│   ├── exceptions.py            # Typed exceptions (NotFoundError, AlreadyExistsError, ...)
│   ├── security.py              # async hash/verify password (bcrypt via executor), JWT
│   └── types.py                 # IDType, UNSET sentinel
├── dependencies/                # Dishka providers
│   ├── config.py                # Settings (APP scope)
│   ├── db.py                    # DatabaseHelper (APP), UoW (REQUEST, yield-based)
│   ├── auth.py                  # AuthService (REQUEST)
│   └── otp.py                   # EmailSender (APP), OtpService (REQUEST)
├── handlers/
│   └── auth.py                  # gRPC AuthHandler — exception → StatusCode mapping
├── services/
│   ├── auth.py                  # Registration, login, tokens, profile
│   └── otp.py                   # OTP generation, sending, verification
└── infra/
    ├── db/
    │   ├── helper.py            # SQLAlchemy async engine + session factory
    │   ├── uow.py               # UnitOfWork (AsyncContextManager)
    │   ├── models/              # User, RefreshToken, OtpRequest
    │   └── repositories/        # BaseRepository[T], UserRepository, RefreshTokenRepository, OtpRequestRepository
    └── email/
        └── sender.py            # EmailSender — fire-and-forget via asyncio.create_task
```

## RPC Methods

- Register, Login, RefreshTokens, Logout, GetMe, GetUserByEmail, ValidateToken, SendOtp, VerifyOtp
- Public (Register, Login, SendOtp, VerifyOtp) — no user_id
- GetUserByEmail — internal (for adding members by email)

## Protobuf Imports

Import proto modules as a whole, not individual classes:
```python
from placebrain_contracts import auth_pb2 as auth_pb
# auth_pb.LoginRequest(...), auth_pb.LoginResponse(...)
```
Exception: `AuthServiceServicer`, `add_AuthServiceServicer_to_server` — imported individually from `auth_pb2_grpc`.

## Error Handling

Services throw **typed exceptions** from `core/exceptions.py`. Handlers catch specific types:

| Exception               | gRPC StatusCode      |
|--------------------------|----------------------|
| `NotFoundError`          | `NOT_FOUND`          |
| `AlreadyExistsError`     | `ALREADY_EXISTS`     |
| `InvalidCredentialsError`| `UNAUTHENTICATED`    |
| `EmailNotVerifiedError`  | `FAILED_PRECONDITION`|
| `CooldownError`          | `RESOURCE_EXHAUSTED` |
| `MaxAttemptsExceededError`| `RESOURCE_EXHAUSTED`|
| `InvalidCodeError`       | `INVALID_ARGUMENT`   |
| `ValueError` (UUID)      | `INVALID_ARGUMENT`   |

**Do not parse error strings** (`if "already" in msg`) — always catch by exception type.

## UnitOfWork

UoW is managed via **DI teardown** (yield-based provider in `dependencies/db.py`). Session opens on REQUEST scope entry, commit/rollback on exit.

**Services do not wrap calls in `async with self.uow:`** — they work with repositories directly via `self.uow.user_repository.*`.

## DTO

Services return **DTOs from `core/dto.py`**, not ORM models:
- `get_me()`, `get_user_by_email()` → `UserDTO`
- `validate_token()` → `TokenClaims`

## bcrypt

`hash_password` and `verify_password` in `core/security.py` are **async**, bcrypt is called via `loop.run_in_executor()`. Always use `await`.
