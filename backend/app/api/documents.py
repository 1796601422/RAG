import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models.chunk import Chunk
from app.models.document import Document, DocumentStatus
from app.schemas.document import DocumentDetail, DocumentSummary, UploadResponse
from app.services.keyword_store import get_keyword_store
from app.services.task_manager import get_task_manager
from app.services.vector_store import get_vector_store


router = APIRouter(prefix="/documents", tags=["documents"])


def _document_summary(db: Session, document: Document) -> DocumentSummary:
    chunk_count = db.scalar(select(func.count(Chunk.id)).where(Chunk.document_id == document.id)) or 0
    return DocumentSummary(
        id=document.id,
        filename=document.filename,
        file_type=document.file_type,
        status=document.status,
        error_message=document.error_message,
        chunk_count=chunk_count,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> UploadResponse:
    settings = get_settings()
    suffix = Path(file.filename or "").suffix.lower().lstrip(".")
    if suffix not in settings.allowed_extensions:
        raise HTTPException(status_code=400, detail="Unsupported file type.")

    document_id = str(uuid4())
    storage_name = f"{document_id}_{Path(file.filename or 'document').name}"
    storage_path = settings.raw_storage_path / storage_name
    with storage_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    document = Document(
        id=document_id,
        filename=file.filename or storage_name,
        file_type=suffix,
        storage_path=str(storage_path),
        status=DocumentStatus.uploaded,
    )
    db.add(document)
    db.commit()

    get_task_manager().submit_index(document.id)
    return UploadResponse(
        document_id=document.id,
        status=DocumentStatus.uploaded,
        message="Document uploaded. Indexing started in the background.",
    )


@router.get("", response_model=list[DocumentSummary])
def list_documents(db: Session = Depends(get_db)) -> list[DocumentSummary]:
    documents = db.scalars(select(Document).order_by(Document.created_at.desc())).all()
    return [_document_summary(db, item) for item in documents]


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: str, db: Session = Depends(get_db)) -> DocumentDetail:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    summary = _document_summary(db, document)
    return DocumentDetail(**summary.model_dump(), storage_path=document.storage_path)


@router.post("/{document_id}/reindex", response_model=UploadResponse)
def reindex_document(document_id: str, db: Session = Depends(get_db)) -> UploadResponse:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    task_manager = get_task_manager()
    if task_manager.is_running(document_id):
        return UploadResponse(
            document_id=document_id,
            status=document.status,
            message="Indexing is already running for this document.",
        )

    document.status = DocumentStatus.uploaded
    document.error_message = None
    db.add(document)
    db.commit()

    submitted = task_manager.submit_index(document_id)
    if not submitted:
        return UploadResponse(
            document_id=document_id,
            status=document.status,
            message="Indexing is already running for this document.",
        )

    return UploadResponse(
        document_id=document_id,
        status=document.status,
        message="Reindex started.",
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, db: Session = Depends(get_db)) -> Response:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    if get_task_manager().is_running(document_id):
        raise HTTPException(
            status_code=409,
            detail="Document is being indexed. Please wait until indexing finishes.",
        )

    chunk_ids = list(
        db.scalars(select(Chunk.chroma_id).where(Chunk.document_id == document_id)).all()
    )
    get_vector_store().delete_ids(chunk_ids)
    get_keyword_store().delete_document(document_id)
    db.execute(delete(Chunk).where(Chunk.document_id == document_id))
    db.delete(document)
    db.commit()

    storage_path = Path(document.storage_path)
    if storage_path.exists():
        storage_path.unlink()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
