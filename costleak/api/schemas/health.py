from pydantic import BaseModel


class HealthResponse(BaseModel):

    status: str
    application: str
    version: str
    api_version: str
    execution_mode: str
    python_version: str
    dependencies: dict[str, str]
