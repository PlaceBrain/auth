# Auth Service

- **Порт:** 50051
- **БД:** auth_db (PostgreSQL)
- **JWT:** HS256, access 15 мин, refresh 30 дней

## RPC-методы

- Register, Login, RefreshTokens, Logout, GetMe, GetUserByEmail, ValidateToken
- Публичные методы (Register, Login) — без user_id
- GetUserByEmail — внутренний (для добавления участников по email)
