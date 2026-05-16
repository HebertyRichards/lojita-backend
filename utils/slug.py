from slugify import slugify as _slugify


def generate_slug(name: str) -> str:
    return _slugify(name, allow_unicode=False)
