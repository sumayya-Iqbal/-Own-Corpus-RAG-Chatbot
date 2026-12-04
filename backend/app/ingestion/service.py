
import gc
import hashlib
import logging
import os
import re
import tempfile
import zipfile

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.models import Document, DocumentChunk
from app.ingestion.extractors import extract_document
from app.ingestion.chunking import chunk_text
from app.ingestion.embeddings import embed_texts, get_embedding_model

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MAX_FILE_SIZE = settings.MAX_UPLOAD_MB * 1024 * 1024


async def upload_document(file: UploadFile, db: Session):
    filename = os.path.basename((file.filename or "").replace("\\", "/"))
    extension = os.path.splitext(filename)[1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only PDF and DOCX files are supported currently.",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File size exceeds the {settings.MAX_UPLOAD_MB} MB limit.",
        )

    # Validate the uploaded file type.
    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=415,
            detail="The uploaded file is not a valid PDF.",
        )

    if extension == ".docx":
        try:
            with zipfile.ZipFile(__import__("io").BytesIO(content)) as archive:
                names = archive.namelist()
                total_uncompressed = sum(
                    item.file_size for item in archive.infolist()
                )

                if (
                    "[Content_Types].xml" not in names
                    or "word/document.xml" not in names
                    or len(names) > 2000
                    or total_uncompressed > 50 * 1024 * 1024
                ):
                    raise ValueError("Invalid or oversized DOCX package.")

        except (zipfile.BadZipFile, ValueError):
            raise HTTPException(
                status_code=415,
                detail="The uploaded file is not a valid DOCX document.",
            )

    file_hash = hashlib.sha256(content).hexdigest()

    existing = db.scalar(
        select(Document).where(Document.file_hash == file_hash)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded.",
        )

    temporary_path = None

    try:
        # Save the upload temporarily for document extraction.
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=extension,
        ) as temporary_file:
            temporary_file.write(content)
            temporary_path = temporary_file.name

        # Extract document text.
        try:
            pages = extract_document(temporary_path, extension)

        except Exception as exc:
            logger.exception(
                "Unable to extract uploaded %s document.",
                extension,
            )
            raise HTTPException(
                status_code=422,
                detail=(
                    "The uploaded document is corrupted, unreadable, "
                    "or could not be processed."
                ),
            ) from exc

        # Normalize extracted text and remove empty pages.
        pages = [
            {
                "page_number": page.get("page_number"),
                "text": re.sub(
                    r"\s+",
                    " ",
                    str(page.get("text", "")),
                ).strip(),
            }
            for page in pages
            if str(page.get("text", "")).strip()
        ]

        if not pages:
            raise HTTPException(
                status_code=422,
                detail="No readable text was found in this document.",
            )

        # Split extracted text into overlapping chunks.
        model = get_embedding_model()
        all_chunks = []

        for page in pages:
            page_chunks = chunk_text(
                page["text"],
                tokenizer=model.tokenizer,
                chunk_size=400,
                overlap=50,
            )

            for chunk in page_chunks:
                all_chunks.append(
                    {
                        "content": chunk,
                        "page_number": page["page_number"],
                    }
                )

        if not all_chunks:
            raise HTTPException(
                status_code=422,
                detail="No text chunks could be generated.",
            )

        # Generate one embedding vector per chunk.
        vectors = embed_texts(
            [chunk["content"] for chunk in all_chunks]
        )

        if len(vectors) != len(all_chunks):
            raise ValueError(
                "Embedding count does not match the number of chunks."
            )

        # Create the document record.
        document = Document(
            filename=filename,
            file_hash=file_hash,
            status="indexed",
        )

        db.add(document)
        db.flush()

        # Save document chunks and their embeddings.
        for index, (chunk, vector) in enumerate(
            zip(all_chunks, vectors)
        ):
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    content=chunk["content"],
                    chunk_index=index,
                    page_number=chunk["page_number"],
                    embedding=vector,
                )
            )

        db.commit()
        db.refresh(document)

        return {
            "message": "Document uploaded, chunked and indexed successfully.",
            "document_id": str(document.id),
            "filename": document.filename,
            "pages_extracted": len(pages),
            "chunks_created": len(all_chunks),
            "embedding_dimensions": len(vectors[0]),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        logger.exception(
            "Document processing failed for %s.",
            filename,
        )
        raise HTTPException(
            status_code=500,
            detail="Document processing failed. Check the backend terminal logs.",
        ) from exc

    finally:
        # Release any PyMuPDF resources before deleting the temporary file.
        if temporary_path and os.path.exists(temporary_path):
            gc.collect()

            try:
                os.remove(temporary_path)

            except PermissionError:
                # Windows may briefly retain a file handle after a failed PDF open.
                gc.collect()

                try:
                    os.remove(temporary_path)

                except OSError:
                    logger.warning(
                        "Could not remove temporary file: %s",
                        temporary_path,
                    )

            except OSError:
                logger.warning(
                    "Could not remove temporary file: %s",
                    temporary_path,
                )