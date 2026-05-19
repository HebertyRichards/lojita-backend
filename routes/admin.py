from fastapi import APIRouter, Depends, HTTPException, status
from helpers.dependencies import require_staff, require_founder
from helpers.exceptions import AppException, ERROR_TYPE_MAP
from services.auth_service import AuthService

admin_tag = {"name": "Admin", "description": "Gestão de usuários — restrito a ADMIN e FOUNDER."}
router = APIRouter(prefix="/admin", tags=[admin_tag["name"]])

ALLOWED_ROLES = ("CUSTOMER", "ADMIN", "FOUNDER")


@router.get("/users")
async def list_users(
    _staff: dict = Depends(require_staff),
    auth_service: AuthService = Depends(),
):
    try:
        res = (
            await auth_service.supabase_admin
            .from_("profiles")
            .select("*")
            .order("created_at", desc=True)
            .execute()
        )
        return [
            {
                "id": str(p["id"]),
                "name": p["name"],
                "role": p["role"],
                "avatarUrl": p.get("avatar_url"),
                "createdAt": p["created_at"],
            }
            for p in res.data
        ]
    except Exception:
        raise HTTPException(status_code=500, detail="Erro ao listar usuários.")


@router.patch("/users/{user_id}/role")
async def set_user_role(
    user_id: str,
    body: dict,
    founder: dict = Depends(require_founder),
    auth_service: AuthService = Depends(),
):
    role = body.get("role")
    if role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Role inválida. Use: {', '.join(ALLOWED_ROLES)}.",
        )
    if founder.get("id") == user_id and role != "FOUNDER":
        raise HTTPException(status_code=400, detail="Você não pode rebaixar sua própria conta de fundador.")

    try:
        res = (
            await auth_service.supabase_admin
            .from_("profiles")
            .update({"role": role})
            .eq("id", user_id)
            .execute()
        )
        if not res.data:
            raise AppException("NOT_FOUND", "Usuário não encontrado.")
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)

    return {"message": f"Role atualizada para '{role}'."}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    founder: dict = Depends(require_founder),
    auth_service: AuthService = Depends(),
):
    if founder.get("id") == user_id:
        raise HTTPException(status_code=400, detail="Você não pode excluir sua própria conta por aqui.")

    try:
        return await auth_service.delete_user(user_id)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)
