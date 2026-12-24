"""Keeps the tests, which erase everything, away from the databases that matter."""

from sqlalchemy import make_url


def database_identity(url: str) -> tuple[str, int, str | None]:
    """Host, port and name. Neon's pooled and direct addresses reach the same database."""
    parsed = make_url(url)
    endpoint, dot, domain = (parsed.host or "").lower().partition(".")
    return endpoint.removesuffix("-pooler") + dot + domain, parsed.port or 5432, parsed.database


def is_protected(test_url: str, real_urls: list[str]) -> bool:
    return database_identity(test_url) in {database_identity(url) for url in real_urls}
