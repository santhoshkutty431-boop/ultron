"""
ULTRON Stage 8: Document Ingestion Module
"""

from backend.app.modules.memory.ingestion.pipeline import (
    DocumentIngestionPipeline,
    IngestedDocument,
    global_ingestion_pipeline,
)

__all__ = [
    "DocumentIngestionPipeline",
    "IngestedDocument",
    "global_ingestion_pipeline",
]
