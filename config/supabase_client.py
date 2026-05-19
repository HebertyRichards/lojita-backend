import os
from dotenv import load_dotenv

load_dotenv()

supabase_url = os.environ.get("SUPABASE_URL")
supabase_anon_key = os.environ.get("SUPABASE_ANON_KEY")
supabase_service_key = os.environ.get("SUPABASE_SERVICE_KEY")

supabase = None
supabase_admin = None

try:
    from supabase._async.client import AsyncClient, create_client as create_async_client
except ImportError:
    AsyncClient = None
    create_async_client = None


async def init_supabase():
    global supabase, supabase_admin
    if create_async_client is None:
        raise RuntimeError("Cliente async do Supabase não disponível.")
    supabase = await create_async_client(supabase_url, supabase_anon_key)
    supabase_admin = await create_async_client(supabase_url, supabase_service_key)


async def get_supabase() -> AsyncClient:
    if supabase is None:
        await init_supabase()
    return supabase


async def get_supabase_admin() -> AsyncClient:
    if supabase_admin is None:
        await init_supabase()
    return supabase_admin
