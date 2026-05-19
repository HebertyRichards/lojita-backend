import hashlib
import json
import uuid
from fastapi import Depends
from config.supabase_client import get_supabase, get_supabase_admin
from config.redis_client import get_redis
from helpers.exceptions import AppException
from helpers.image import compress_image
from schemas.product import ProductCreate, ProductUpdate, ProductQueryParams
from utils.slug import generate_slug

PRODUCTS_TTL = 300
LIST_VERSION_KEY = "ecom:products:v"


class ProductService:
    def __init__(
        self,
        supabase=Depends(get_supabase),
        supabase_admin=Depends(get_supabase_admin),
        redis=Depends(get_redis),
    ):
        self.supabase = supabase
        self.supabase_admin = supabase_admin
        self.redis = redis

    def _format(self, row: dict) -> dict:
        category = row.get("categories") or {}
        return {
            "id": str(row["id"]),
            "name": row["name"],
            "slug": row["slug"],
            "description": row.get("description"),
            "price": float(row["price"]),
            "stock": row["stock"],
            "imageUrl": row.get("image_url"),
            "isFeatured": row["is_featured"],
            "isActive": row["is_active"],
            "category": {
                "id": str(category.get("id", "")),
                "name": category.get("name", ""),
                "slug": category.get("slug", ""),
                "createdAt": category.get("created_at", ""),
            } if category else None,
            "createdAt": row["created_at"],
        }

    async def _list_cache_key(self, params: ProductQueryParams) -> str:
        v = await self.redis.get(LIST_VERSION_KEY) or "0"
        raw = f"{params.page}{params.limit}{params.search or ''}{params.category_id or ''}"
        h = hashlib.md5(raw.encode()).hexdigest()[:8]
        return f"ecom:products:list:v{v}:{h}"

    async def _invalidate_lists(self) -> None:
        await self.redis.incr(LIST_VERSION_KEY)

    async def list_products(self, params: ProductQueryParams) -> dict:
        cache_key = await self._list_cache_key(params)
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        query = (
            self.supabase.from_("products")
            .select("*, categories(*)", count="exact")
            .eq("is_active", True)
        )
        if params.search:
            query = query.ilike("name", f"%{params.search}%")
        if params.category_id:
            query = query.eq("category_id", params.category_id)

        offset = (params.page - 1) * params.limit
        query = query.range(offset, offset + params.limit - 1).order("created_at", desc=True)

        res = await query.execute()
        total = res.count or 0
        result = {
            "items": [self._format(r) for r in res.data],
            "total": total,
            "page": params.page,
            "limit": params.limit,
            "hasNext": (params.page * params.limit) < total,
        }

        await self.redis.set(cache_key, json.dumps(result), ex=PRODUCTS_TTL)
        return result

    async def get_by_slug(self, slug: str) -> dict:
        cache_key = f"ecom:products:slug:{slug}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        res = await (
            self.supabase.from_("products")
            .select("*, categories(*)")
            .eq("slug", slug)
            .maybe_single()
            .execute()
        )
        if not res.data:
            raise AppException("NOT_FOUND", "Produto não encontrado.")

        result = self._format(res.data)
        await self.redis.set(cache_key, json.dumps(result), ex=PRODUCTS_TTL)
        return result

    async def create_product(self, data: ProductCreate) -> dict:
        cat_res = await (
            self.supabase.from_("categories")
            .select("id")
            .eq("id", str(data.category_id))
            .maybe_single()
            .execute()
        )
        if not cat_res.data:
            raise AppException("NOT_FOUND", "Categoria não encontrada.")

        slug = generate_slug(data.name)
        existing = await (
            self.supabase.from_("products").select("id").eq("slug", slug).maybe_single().execute()
        )
        if existing.data:
            slug = f"{slug}-{uuid.uuid4().hex[:6]}"

        payload = {
            "name": data.name,
            "slug": slug,
            "description": data.description,
            "price": float(data.price),
            "stock": data.stock,
            "image_url": data.image_url,
            "is_featured": data.is_featured,
            "category_id": str(data.category_id),
        }
        res = await self.supabase.from_("products").insert(payload).execute()
        product_id = res.data[0]["id"]

        full = await (
            self.supabase.from_("products")
            .select("*, categories(*)")
            .eq("id", product_id)
            .single()
            .execute()
        )
        result = self._format(full.data)
        await self._invalidate_lists()
        return result

    async def update_product(self, slug: str, data: ProductUpdate) -> dict:
        existing = await (
            self.supabase.from_("products").select("id").eq("slug", slug).maybe_single().execute()
        )
        if not existing.data:
            raise AppException("NOT_FOUND", "Produto não encontrado.")

        payload = {k: v for k, v in data.model_dump().items() if v is not None}
        if "price" in payload:
            payload["price"] = float(payload["price"])
        if "category_id" in payload:
            payload["category_id"] = str(payload["category_id"])

        res = await (
            self.supabase.from_("products").update(payload).eq("slug", slug).execute()
        )
        product_id = res.data[0]["id"]

        full = await (
            self.supabase.from_("products")
            .select("*, categories(*)")
            .eq("id", product_id)
            .single()
            .execute()
        )
        result = self._format(full.data)
        await self.redis.delete(f"ecom:products:slug:{slug}")
        await self._invalidate_lists()
        return result

    async def upload_image(self, slug: str, raw: bytes) -> dict:
        existing = await (
            self.supabase.from_("products")
            .select("id")
            .eq("slug", slug)
            .maybe_single()
            .execute()
        )
        if not existing.data:
            raise AppException("NOT_FOUND", "Produto não encontrado.")

        compressed, mime = compress_image(raw)
        path = f"products/{slug}.webp"

        await self.supabase_admin.storage.from_("product-images").upload(
            path,
            compressed,
            {"content-type": mime, "upsert": "true"},
        )
        url = self.supabase_admin.storage.from_("product-images").get_public_url(path)

        await (
            self.supabase_admin.from_("products")
            .update({"image_url": url})
            .eq("slug", slug)
            .execute()
        )
        await self.redis.delete(f"ecom:products:slug:{slug}")
        await self._invalidate_lists()
        return {"imageUrl": url}

    async def delete_product(self, slug: str) -> dict:
        existing = await (
            self.supabase.from_("products").select("id").eq("slug", slug).maybe_single().execute()
        )
        if not existing.data:
            raise AppException("NOT_FOUND", "Produto não encontrado.")
        await self.supabase.from_("products").delete().eq("slug", slug).execute()
        await self.redis.delete(f"ecom:products:slug:{slug}")
        await self._invalidate_lists()
        return {"message": "Produto removido com sucesso."}
