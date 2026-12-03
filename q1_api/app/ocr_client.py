import httpx
import asyncio
from typing import Optional


class OCRClient:

    def __init__(self, base_url: str, timeout: float = 10.0, max_retries: int = 3):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
    async def parse_identity(self, case_id: str, image_ref: str) -> dict:
        url = f"{self.base_url}/ocr/parse"
        payload = {"case_id": case_id, "image_ref": image_ref}
        last_error = None

        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(url, json=payload)

                    if response.status_code == 200:
                        return response.json()

                    elif response.status_code == 422:
                        error_data = response.json()
                        reason = error_data.get("detail", "Image unreadable")
                        raise OCRError(f"Unreadable image: {reason}", permanent=True)

                    elif response.status_code == 400:
                        error_data = response.json()
                        reason = error_data.get("detail", "Bad request")
                        raise OCRError(f"Bad request: {reason}", permanent=True)

                    elif response.status_code == 500:
                        last_error = OCRError("Service returned 500", permanent=False)
                        if attempt < self.max_retries - 1:
                            await self._backoff(attempt)
                            continue

                    else:
                        raise OCRError(f"Unexpected status {response.status_code}", permanent=True)

            except httpx.TimeoutException:
                last_error = OCRError("Request timeout", permanent=False)
                if attempt < self.max_retries - 1:
                    await self._backoff(attempt)
                    continue

            except httpx.RequestError as e:
                last_error = OCRError(f"Network error: {str(e)}", permanent=False)
                if attempt < self.max_retries - 1:
                    await self._backoff(attempt)
                    continue

        raise OCRError(f"Retries exhausted: {last_error}", permanent=False)

    async def _backoff(self, attempt: int):
        delay = 2 ** attempt

        await asyncio.sleep(delay)


class OCRError(Exception):

    def __init__(self, message: str, permanent: bool = False):
        super().__init__(message)
        self.message = message
        self.permanent = permanent
