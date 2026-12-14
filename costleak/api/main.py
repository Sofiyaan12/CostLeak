from costleak.version import VERSION
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from costleak.api.routes.health import router as health_router


app = FastAPI(
    title="CostLeak API",
    description=(
        "Open-source financial intelligence, "
        "expenditure analysis, investigation "
        "and recovery tracking."
    ),
    version=VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


app.include_router(
    health_router,
    prefix="/api/v1",
)


@app.get("/", tags=["System"])
def root():

    return {
        "application": "CostLeak",
        "description": "Financial Intelligence Engine",
        "version": VERSION,
        "api_version": "v1",
        "documentation": "/docs",
        "health": "/api/v1/health",
    }


from costleak.api.routes.analysis import router as analysis_router

app.include_router(
    analysis_router,
    prefix="/api/v1",
)


from costleak.api.routes.reporting import router as reporting_router

app.include_router(
    reporting_router,
    prefix="/api/v1",
)


from costleak.api.routes.workflows import router as workflow_router

app.include_router(
    workflow_router,
    prefix="/api/v1",
)

from costleak.api.routes.warehouse import router as warehouse_router
app.include_router(warehouse_router,prefix='/api/v1')

from costleak.enterprise.security import guard
app.middleware('http')(guard)
