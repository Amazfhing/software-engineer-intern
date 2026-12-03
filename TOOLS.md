# Tool usage record

| Tool or source | Use | Ownership | Files materially influenced |
|---|---|---|---|
| Claude Code | Boilerplate generation: FastAPI routers, Motor database setup, HTTP client wrappers, Pydantic models, pytest fixtures | Generated scaffolding reviewed and integrated | q1_api/app/main.py, database.py, models.py, routers/*.py, tests/conftest.py |
| Claude Code | First-draft implementation: Background processor, CSV parsing, export generation, Docker Compose, scripts | Implemented from specifications that I have defined | q1_api/app/background.py, batch_service.py, export_service.py, validation.py, q3_deploy/* |
| Motor Documentation | Async MongoDB: Connection management, aggregation pipelines, cursor operations | Referenced for driver API | q1_api/app/database.py, batch_service.py |
| httpx Documentation | Async HTTP: Timeout configuration, exception types, retry patterns | Referenced for client behavior | q1_api/app/ocr_client.py, onboarding_client.py |
| nginx Documentation | Reverse proxy: proxy_pass path preservation, client_max_body_size, timeout settings | Referenced for proxy configuration | q3_deploy/nginx.conf |


Record AI interactions that influenced design or generated code in [AI_LOG.md](AI_LOG.md).
