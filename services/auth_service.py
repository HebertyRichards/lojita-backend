import hashlib
import json
import os
from datetime import datetime, timezone
from fastapi import Depends
from config.supabase_client import get_supabase, get_supabase_admin
from config.redis_client import get_redis
from helpers.exceptions import AppException
from schemas.auth import UserRegister, UserLogin, PasswordReset, ChangePassword

SESSION_TTL = 300


def _session_key(token: str) -> str:
    return f"ecom:session:{hashlib.sha256(token.encode()).hexdigest()[:24]}"


class AuthService:
    def __init__(
        self,
        supabase=Depends(get_supabase),
        supabase_admin=Depends(get_supabase_admin),
        redis=Depends(get_redis),
    ):
        self.supabase = supabase
        self.supabase_admin = supabase_admin
        self.redis = redis

    async def register_user(self, data: UserRegister) -> dict:
        try:
            session = await self.supabase.auth.sign_up({
                "email": data.email,
                "password": data.password,
                "options": {"data": {"name": data.name}},
            })
            if not session.user:
                raise AppException("INTERNAL_SERVER_ERROR", "Falha ao registrar usuário.")
        except AppException:
            raise
        except Exception as e:
            msg = str(e).lower()
            if "already registered" in msg:
                raise AppException("CONFLICT", "Este e-mail já está em uso.")
            raise AppException("INTERNAL_SERVER_ERROR", "Não foi possível registrar o usuário.")

        return {"message": "Conta criada com sucesso!"}

    async def login_user(self, data: UserLogin) -> dict:
        try:
            session = await self.supabase.auth.sign_in_with_password({
                "email": data.email,
                "password": data.password,
            })
            if not session.session:
                raise AppException("INTERNAL_SERVER_ERROR", "Não foi possível criar a sessão.")

            user_id = str(session.user.id)

            profile_res = await (
                self.supabase.from_("profiles")
                .select("role")
                .eq("id", user_id)
                .single()
                .execute()
            )
            if not profile_res.data:
                raise AppException("NOT_FOUND", "Perfil de usuário não encontrado.")

        except AppException:
            raise
        except Exception as e:
            msg = str(e).lower()
            if "invalid login credentials" in msg:
                raise AppException("UNAUTHORIZED", "E-mail ou senha inválidos.")
            raise AppException("INTERNAL_SERVER_ERROR", "Erro durante o login.")

        return {
            "accessToken": session.session.access_token,
            "refreshToken": session.session.refresh_token,
        }

    async def get_user_by_token(self, token: str) -> dict:
        cache_key = _session_key(token)
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        try:
            user_res = await self.supabase.auth.get_user(token)
            user = user_res.user
            if not user:
                raise Exception("Usuário não encontrado")

            profile_res = await (
                self.supabase.from_("profiles")
                .select("name, role, avatar_url")
                .eq("id", str(user.id))
                .single()
                .execute()
            )
            if not profile_res.data:
                raise AppException("NOT_FOUND", "Perfil não encontrado.")

            user_data = {
                "id": str(user.id),
                "email": user.email,
                "name": profile_res.data["name"],
                "role": profile_res.data["role"],
                "avatarUrl": profile_res.data.get("avatar_url"),
            }
        except AppException:
            raise
        except Exception:
            raise AppException("UNAUTHORIZED", "Token inválido ou expirado.")

        await self.redis.set(cache_key, json.dumps(user_data), ex=SESSION_TTL)
        return user_data

    async def logout_user(self, access_token: str | None) -> None:
        if access_token:
            await self.redis.delete(_session_key(access_token))

    async def send_recovery_email(self, email: str) -> dict:
        try:
            redirect_url = f"{os.environ.get('FRONTEND_URL', 'http://localhost:3000')}/reset-password"
            await self.supabase.auth.reset_password_email(email, redirect_to=redirect_url)
        except Exception as e:
            if "429" in str(e):
                raise AppException("TOO_MANY_REQUESTS", "Muitas tentativas. Aguarde antes de tentar novamente.")
            raise AppException("INTERNAL_SERVER_ERROR", "Não foi possível processar a solicitação.")
        return {"message": "Se uma conta com este e-mail existir, um link de recuperação foi enviado."}

    def _check_password_cooldown(self, app_metadata: dict) -> None:
        password_updated_at = (app_metadata or {}).get("password_updated_at")
        if not password_updated_at:
            return
        last_change = datetime.fromisoformat(password_updated_at)
        if last_change.tzinfo is None:
            last_change = last_change.replace(tzinfo=timezone.utc)
        elapsed_days = (datetime.now(timezone.utc) - last_change).total_seconds() / 86400
        if elapsed_days < 7:
            remaining = 7 - int(elapsed_days)
            raise AppException(
                "TOO_MANY_REQUESTS",
                f"Aguarde {remaining} dia(s) antes de alterar a senha novamente.",
            )

    async def _record_password_change(self, user_id: str) -> None:
        await self.supabase_admin.auth.admin.update_user_by_id(
            user_id,
            {"app_metadata": {"password_updated_at": datetime.now(timezone.utc).isoformat()}},
        )

    async def reset_password_with_token(self, data: PasswordReset) -> dict:
        try:
            user_res = await self.supabase.auth.get_user(data.token)
            user = user_res.user
            if not user:
                raise Exception("Token inválido")
        except Exception:
            raise AppException("UNAUTHORIZED", "Token de recuperação inválido ou expirado.")

        self._check_password_cooldown(user.app_metadata or {})

        try:
            await self.supabase_admin.auth.admin.update_user_by_id(
                str(user.id), {"password": data.new_password}
            )
        except Exception as e:
            if "at least 6" in str(e).lower():
                raise AppException("BAD_REQUEST", "A senha deve ter pelo menos 6 caracteres.")
            raise AppException("INTERNAL_SERVER_ERROR", "Não foi possível atualizar a senha.")

        await self._record_password_change(str(user.id))
        await self.redis.delete(_session_key(data.token))
        return {"message": "Senha redefinida com sucesso!"}

    async def change_password(self, access_token: str, data: ChangePassword) -> dict:
        try:
            user_res = await self.supabase.auth.get_user(access_token)
            user = user_res.user
        except Exception:
            raise AppException("UNAUTHORIZED", "Sessão inválida.")

        self._check_password_cooldown(user.app_metadata or {})

        try:
            await self.supabase.auth.sign_in_with_password({
                "email": user.email,
                "password": data.current_password,
            })
        except Exception:
            raise AppException("UNAUTHORIZED", "Senha atual incorreta.")

        try:
            await self.supabase_admin.auth.admin.update_user_by_id(
                str(user.id), {"password": data.new_password}
            )
        except Exception as e:
            if "at least 6" in str(e).lower():
                raise AppException("BAD_REQUEST", "A senha deve ter pelo menos 6 caracteres.")
            raise AppException("INTERNAL_SERVER_ERROR", "Não foi possível atualizar a senha.")

        await self._record_password_change(str(user.id))
        await self.redis.delete(_session_key(access_token))
        return {"message": "Senha alterada com sucesso!"}

    async def delete_user(self, user_id: str) -> dict:
        try:
            await self.supabase_admin.auth.admin.delete_user(user_id)
        except Exception:
            raise AppException("INTERNAL_SERVER_ERROR", "Não foi possível excluir o usuário.")
        return {"message": "Usuário excluído com sucesso."}
