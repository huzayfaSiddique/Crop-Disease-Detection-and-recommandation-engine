"""
Main FastAPI application entrypoint with lifespan model warmup and CORS.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from backend.app import config
from backend.app.api.routes import router as api_router
from backend.app.services.model_service import ModelService


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Loads the PyTorch/TorchScript model into memory on startup (zero cold-start).
    """
    print("\n" + "=" * 60)
    print(f"🌱 Initializing {config.API_TITLE} (v{config.API_VERSION})")
    print("=" * 60)
    # Warm-load model singleton
    model_service = ModelService.get_instance()
    model_service.load()
    print("🚀 FastAPI server startup ready. Accepting requests!\n")
    yield
    print("\n🛑 Shutting down CropTriage backend cleanly.")


app = FastAPI(
    title=config.API_TITLE,
    version=config.API_VERSION,
    description=config.API_DESCRIPTION,
    lifespan=lifespan
)

# CORS middleware for React / Vite frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes under /api
app.include_router(api_router, prefix="/api")


@app.get("/", include_in_schema=False)
async def root():
    """
    Redirects root requests directly to interactive Swagger docs.
    """
    return RedirectResponse(url="/docs")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
