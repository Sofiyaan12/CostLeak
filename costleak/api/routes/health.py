from costleak.version import VERSION
import platform
from importlib.metadata import version

from fastapi import APIRouter

from costleak.api.schemas.health import HealthResponse


router = APIRouter(
    prefix="/health",
    tags=["System"],
)


@router.get("", response_model=HealthResponse)
def health_check():

    return HealthResponse(
        status="ok",
        application="CostLeak",
        version=VERSION,
        api_version="v1",
        execution_mode="local",
        python_version=platform.python_version(),
        dependencies={
            "fastapi": version("fastapi"),
            "polars": version("polars"),
            "duckdb": version("duckdb"),
            "pydantic": version("pydantic"),
        },
    )
