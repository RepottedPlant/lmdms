"""
Main FastAPI application entry point
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.core.config import get_settings
from app.api.v1.router import api_router
from app.api.v1.async_dataset import router as async_dataset_router

# Load environment variables
load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    print("🚀 Starting Delivery Optimization System...")
    yield
    # Shutdown
    print("📦 Shutting down Delivery Optimization System...")




def create_app() -> FastAPI:
    """Create and configure the FastAPI application"""
    settings = get_settings()
    
    app = FastAPI(
        title="Delivery Optimization API",
        description="API for delivery route optimization with depot siting",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure properly for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API routers
    app.include_router(api_router, prefix="/api/v1")
    app.include_router(async_dataset_router, prefix="/api/v1/async", tags=["async-datasets"])


    # Health check endpoints
    @app.get("/health")
    @app.get("/healthz")
    async def health_check():
        """Health check endpoint"""
        return {"status": "ok", "service": "delivery-optimization"}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
    )
