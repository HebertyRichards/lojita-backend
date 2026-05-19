import hashlib
import json
from fastapi import Depends
from config.supabase_client import get_supabase
from config.redis_client import get_redis
from helpers.exceptions import AppException
from schemas.category import CategoryCreate, CategoryUpdate
from utils.slug import generate_slug

CATEGORIES_TTL = 600
VERSION_KEY = "ecom:categories:v"


class CategoryService:
    def __init__(
        self,
        supabase=Depends(get_supabase),
        redis=Depends(get_redis),
    ):
        self.supabase = supabase
        self.redis = redis

    def _format(self, row: dict) -> dict:
        return {
            "id": str(row["id"]),
            "name": row["name"],
            "slug": row["slug"],
            "description": row.get("description"),
            "createdAt": row["created_at"],
        }

    async def _cache_key(self) -> str:
        v = await self.redis.get(VERSION_KEY) or "0"
        return f"ecom:categories:list:v{v}"

    async def _invalidate(self) -> None:
        await self.redis.incr(VERSION_KEY)

    async def list_categories(self) -> list[dict]:
        cache_key = await self._cache_key()
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        res = await self.supabase.from_("categories").select("*").order("name").execute()
        result = [self._format(r) for r in res.data]

        await self.redis.set(cache_key, json.dumps(result), ex=CATEGORIES_TTL)
        return result

    async def get_by_slug(self, slug: str) -> dict:
        res = await (
            self.supabase.from_("categories").select("*").eq("slug", slug).maybe_single().execute()
        )
        if not res.data:
            raise AppException("NOT_FOUND", "Categoria não encontrada.")
        return self._format(res.data)

    async def create_category(self, data: CategoryCreate) -> dict:
        slug = generate_slug(data.name)
        existing = await (
            self.supabase.from_("categories").select("id").eq("slug", slug).maybe_single().execute()
        )
        if existing.data:
            raise AppException("CONFLICT", "Já existe uma categoria com este nome.")

        payload = {"name": data.name, "slug": slug}
        if data.description:
            payload["description"] = data.description

        res = await self.supabase.from_("categories").insert(payload).execute()
        await self._invalidate()
        return self._format(res.data[0])

    async def update_category(self, slug: str, data: CategoryUpdate) -> dict:
        payload = {k: v for k, v in data.model_dump().items() if v is not None}
        if not payload:
            raise AppException("BAD_REQUEST", "Nenhum campo para atualizar.")

        res = await (
            self.supabase.from_("categories").update(payload).eq("slug", slug).execute()
        )
        if not res.data:
            raise AppException("NOT_FOUND", "Categoria não encontrada.")
        await self._invalidate()
        return self._format(res.data[0])

    async def delete_category(self, slug: str) -> dict:
        existing = await (
            self.supabase.from_("categories").select("id").eq("slug", slug).maybe_single().execute()
        )
        if not existing.data:
            raise AppException("NOT_FOUND", "Categoria não encontrada.")
        await self.supabase.from_("categories").delete().eq("slug", slug).execute()
        await self._invalidate()
        return {"message": "Categoria removida com sucesso."}
