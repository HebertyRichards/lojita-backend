from fastapi import APIRouter, Depends, HTTPException, Request, status
from helpers.dependencies import get_current_token
from helpers.exceptions import AppException, ERROR_TYPE_MAP
from schemas.auth import UserRegister, UserLogin, PasswordRecovery, PasswordReset, ChangePassword
from services.auth_service import AuthService

auth_tag = {"name": "Autenticação", "description": "Registro, login, sessão e gerenciamento de senha."}
router = APIRouter(prefix="/auth", tags=[auth_tag["name"]])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, auth_service: AuthService = Depends()):
    try:
        return await auth_service.register_user(data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.post("/login")
async def login(data: UserLogin, auth_service: AuthService = Depends()):
    try:
        return await auth_service.login_user(data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.post("/logout")
async def logout(request: Request, auth_service: AuthService = Depends()):
    access_token = request.cookies.get("sb-access-token")
    await auth_service.logout_user(access_token)
    return {"message": "Logout realizado com sucesso."}


@router.get("/session")
async def session(
    access_token: str = Depends(get_current_token),
    auth_service: AuthService = Depends(),
):
    try:
        return await auth_service.get_user_by_token(access_token)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.post("/recover-password")
async def recover_password(data: PasswordRecovery, auth_service: AuthService = Depends()):
    try:
        return await auth_service.send_recovery_email(data.email)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.post("/reset-password")
async def reset_password(data: PasswordReset, auth_service: AuthService = Depends()):
    try:
        return await auth_service.reset_password_with_token(data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.put("/change-password")
async def change_password(
    data: ChangePassword,
    access_token: str = Depends(get_current_token),
    auth_service: AuthService = Depends(),
):
    try:
        return await auth_service.change_password(access_token, data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)
