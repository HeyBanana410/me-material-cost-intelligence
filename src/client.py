"""Small async HTTP client with bounded retries and backoff."""
import asyncio
import random

import httpx


class AsyncRetryClient:
    def __init__(self, *, attempts: int = 4, timeout: float = 20.0, client=None):
        self.attempts = attempts
        self._client = client or httpx.AsyncClient(timeout=timeout, follow_redirects=True)
        self._owns_client = client is None

    async def get_json(self, url: str):
        return await self._get(url, httpx.Response.json)

    async def get_text(self, url: str) -> str:
        return await self._get(url, lambda response: response.content.decode("utf-8-sig"))

    async def _get(self, url, decode):
        for attempt in range(self.attempts):
            try:
                response = await self._client.get(url)
                response.raise_for_status()
                return decode(response)
            except (httpx.HTTPError, ValueError) as error:
                if isinstance(error, httpx.HTTPStatusError):
                    status = error.response.status_code
                    if status not in (408, 429) and status < 500:
                        raise
                if attempt + 1 == self.attempts:
                    raise
            await asyncio.sleep(min(8.0, 0.5 * (2 ** attempt)) + random.random() * 0.1)

    async def close(self):
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        await self.close()
