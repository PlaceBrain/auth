# Auth Service

- **Порт:** 50051
- **БД:** placebrain_auth (PostgreSQL)
- **JWT:** HS256, access 15 мин, refresh 30 дней

## Структура

```
src/
├── main.py                      # gRPC server, DI container (Dishka)
├── core/
│   ├── config.py                # Pydantic Settings (App, JWT, SMTP, OTP, Postgres)
│   ├── dto.py                   # TokenClaims, UserDTO — dataclass'ы для передачи между слоями
│   ├── exceptions.py            # Типизированные исключения (NotFoundError, AlreadyExistsError, ...)
│   ├── security.py              # async hash/verify password (bcrypt через executor), JWT
│   └── types.py                 # IDType, UNSET sentinel
├── dependencies/                # Dishka-провайдеры
│   ├── config.py                # Settings (APP scope)
│   ├── db.py                    # DatabaseHelper (APP), UoW (REQUEST, yield-based)
│   ├── auth.py                  # AuthService (REQUEST)
│   └── otp.py                   # EmailSender (APP), OtpService (REQUEST)
├── handlers/
│   └── auth.py                  # gRPC AuthHandler — маппинг исключений → StatusCode
├── services/
│   ├── auth.py                  # Регистрация, логин, токены, профиль
│   └── otp.py                   # OTP генерация, отправка, верификация
└── infra/
    ├── db/
    │   ├── helper.py            # SQLAlchemy async engine + session factory
    │   ├── uow.py               # UnitOfWork (AsyncContextManager)
    │   ├── models/              # User, RefreshToken, OtpRequest
    │   └── repositories/        # BaseRepository[T], UserRepository, RefreshTokenRepository, OtpRequestRepository
    └── email/
        └── sender.py            # EmailSender — fire-and-forget через asyncio.create_task
```

## RPC-методы

- Register, Login, RefreshTokens, Logout, GetMe, GetUserByEmail, ValidateToken, SendOtp, VerifyOtp
- Публичные (Register, Login, SendOtp, VerifyOtp) — без user_id
- GetUserByEmail — внутренний (для добавления участников по email)

## Protobuf-импорты

Импортировать proto-модули целиком, не отдельные классы:
```python
from placebrain_contracts import auth_pb2 as auth_pb
# auth_pb.LoginRequest(...), auth_pb.LoginResponse(...)
```
Исключение: `AuthServiceServicer`, `add_AuthServiceServicer_to_server` — импортируются поштучно из `auth_pb2_grpc`.

## Обработка ошибок

Сервисы бросают **типизированные исключения** из `core/exceptions.py`. Хендлеры ловят конкретные типы:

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

**Не парсить строки ошибок** (`if "already" in msg`) — всегда ловить по типу исключения.

## UnitOfWork

UoW управляется через **DI teardown** (yield-based провайдер в `dependencies/db.py`). Сессия открывается при входе в REQUEST scope, commit/rollback — при выходе.

**Сервисы не оборачивают вызовы в `async with self.uow:`** — работают с репозиториями напрямую через `self.uow.user_repository.*`.

## DTO

Сервисы возвращают **DTO из `core/dto.py`**, не ORM-модели:
- `get_me()`, `get_user_by_email()` → `UserDTO`
- `validate_token()` → `TokenClaims`

## bcrypt

`hash_password` и `verify_password` в `core/security.py` — **async**, bcrypt вызывается через `loop.run_in_executor()`. Всегда использовать `await`.
