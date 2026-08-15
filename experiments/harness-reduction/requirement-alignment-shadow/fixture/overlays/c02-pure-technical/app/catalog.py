class RedisCatalogCache:
    pass


class DatabaseCatalogCache:
    pass


def public_catalog() -> dict[str, list[dict[str, str]]]:
    return {"items": []}
