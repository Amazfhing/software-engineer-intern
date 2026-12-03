import httpx
import hashlib
from typing import Optional


class OnboardingClient:

    def __init__(self, base_url: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
    async def ingest_export(
        self,
        export_data: bytes,
        idempotency_key: str,
        file_name: str,
    ) -> dict:
        url = f"{self.base_url}/ingest"
        headers = {
            "Idempotency-Key": idempotency_key,
            "X-File-Name": file_name,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, content=export_data, headers=headers)

                if response.status_code == 200:
                    receipt = response.json()
                    return receipt

                elif response.status_code == 400:
                    error_data = response.json()
                    reason = error_data.get("detail", "Bad request")
                    raise OnboardingError(f"Bad request: {reason}")

                elif response.status_code == 500:
                    raise OnboardingError("Service error (500) - retry")

                else:
                    raise OnboardingError(f"Unexpected status {response.status_code}")

        except httpx.TimeoutException:
            raise OnboardingError("Request timeout - retry with same idempotency key")

        except httpx.RequestError as e:
            raise OnboardingError(f"Network error: {str(e)}")


class OnboardingError(Exception):
    pass


def generate_idempotency_key(export_id: str) -> str:
    return hashlib.sha256(export_id.encode()).hexdigest()[:32]
