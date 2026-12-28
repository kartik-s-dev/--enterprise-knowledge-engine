
import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from app.generation.query_pipeline import EnterpriseQueryPipeline


# Configure application logging.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    pipeline = None

    try:
        logger.info("Initializing Enterprise Query Pipeline")

        pipeline = EnterpriseQueryPipeline()
        app.state.pipeline = pipeline

        logger.info(
            "Enterprise Query Pipeline initialized successfully"
        )

        yield

    except Exception:
        logger.exception("Application startup failed")
        raise

    finally:
        if pipeline is not None:
            try:
                pipeline.close()
                logger.info("Query pipeline resources released")
            except Exception:
                logger.exception("Pipeline cleanup failed")

        app.state.pipeline = None


app = FastAPI(
    title="Enterprise Knowledge Intelligence Engine",
    description=(
        "Enterprise knowledge retrieval API "
        "using Hybrid RAG, GraphRAG and RBAC."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


class QueryRequest(BaseModel):

    query: str = Field(
        ...,
        min_length=1,
        max_length=2000,
    )

    role: Literal[
        "employee",
        "incident_responder",
    ] = "employee"

    entity_ids: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    retrieval_limit: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    graph_depth: int = Field(
        default=2,
        ge=1,
        le=3,
    )


@app.get("/")
def root():

    return {
        "message": "Enterprise Knowledge Intelligence Engine API",
        "docs": "/docs",
        "health": "/health",
        "query_endpoint": "/query",
    }


@app.get("/health")
def health_check(request: Request):

    pipeline_ready = getattr(
        request.app.state,
        "pipeline",
        None,
    ) is not None

    return {
        "status": "healthy" if pipeline_ready else "starting",
        "service": "enterprise-knowledge-engine",
        "pipeline_ready": pipeline_ready,
    }


@app.post("/query")
def query_knowledge(
    payload: QueryRequest,
    request: Request,
):

    pipeline = getattr(
        request.app.state,
        "pipeline",
        None,
    )

    if pipeline is None:
        raise HTTPException(
            status_code=503,
            detail="Query pipeline is not available.",
        )

    try:

        result = pipeline.answer(
            query=payload.query,
            role=payload.role,
            entity_ids=payload.entity_ids,
            retrieval_limit=payload.retrieval_limit,
            graph_depth=payload.graph_depth,
        )

        return result

    except PermissionError as exc:

        logger.warning(
            "Access denied for role=%s, entity_ids=%s",
            payload.role,
            payload.entity_ids,
        )

        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access the requested evidence.",
        ) from exc

    except ValueError as exc:

        logger.warning(
            "Invalid query request: %s",
            str(exc),
        )

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:

        logger.exception(
            "Unexpected query processing failure"
        )

        raise HTTPException(
            status_code=500,
            detail="Query processing failed.",
        ) from exc
