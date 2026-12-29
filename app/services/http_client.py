import httpx

TIMEOUT_SECONDS = 10.0


def create_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
