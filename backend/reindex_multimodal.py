
import hashlib
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, func, select

# ==========================================
# PROJECT CONFIGURATION
# ==========================================

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import SessionLocal
from app.db.models import Document, DocumentChunk
from app.ingestion.extractors import extract_document
from app.ingestion.chunking import chunk_text
from app.ingestion.embeddings import embed_texts, get_embedding_model


DOCUMENT_ID = UUID("a99ba344-2bbc-454c-90a8-2252364622e3")

PDF_PATH = (
    BACKEND_DIR
    / "test_files"
    / "Acme_Corp_RAG_Multimodal_Test_Document.pdf"
)

EXPECTED_FILENAME = "Acme_Corp_RAG_Multimodal_Test_Document.pdf"


# ==========================================
# STEP 1: VALIDATE THE PDF
# ==========================================

if not PDF_PATH.exists():
    raise FileNotFoundError(f"PDF not found: {PDF_PATH}")

file_bytes = PDF_PATH.read_bytes()
current_file_hash = hashlib.sha256(file_bytes).hexdigest()

with SessionLocal() as db:
    document = db.scalar(
        select(Document).where(Document.id == DOCUMENT_ID)
    )

    if document is None:
        raise RuntimeError("Existing document record was not found.")

    if document.filename != EXPECTED_FILENAME:
        raise RuntimeError("Document filename does not match.")

    if document.file_hash != current_file_hash:
        raise RuntimeError(
            "PDF hash does not match the database record. "
            "Stopping without changing anything."
        )

    old_chunks_count = db.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .where(DocumentChunk.document_id == DOCUMENT_ID)
    )

    original_hash = document.file_hash

print("\nExisting document verified.")
print("Document ID:", DOCUMENT_ID)
print("Existing chunks:", old_chunks_count)
print("PDF hash matches database record.")


# ==========================================
# STEP 2: EXTRACT TEXT INCLUDING OCR
# ==========================================

print("\nExtracting PDF text and scanned images...")

pages = extract_document(str(PDF_PATH), ".pdf")

if not pages:
    raise RuntimeError("No readable text extracted.")

print("Pages extracted:", len(pages))


# ==========================================
# STEP 3: CREATE CHUNKS
# ==========================================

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
        all_chunks.append({
            "content": chunk,
            "page_number": page["page_number"],
        })

if not all_chunks:
    raise RuntimeError("No chunks generated.")

# Confirm that the important OCR information exists.
combined_text = "\n".join(
    chunk["content"] for chunk in all_chunks
).lower()

required_phrases = [
    "20 working days",
    "5 working days",
    "human resources",
]

missing_phrases = [
    phrase
    for phrase in required_phrases
    if phrase not in combined_text
]

if missing_phrases:
    raise RuntimeError(
        f"Required OCR information missing: {missing_phrases}"
    )

print("New chunks generated:", len(all_chunks))
print("Required OCR information verified.")


# ==========================================
# STEP 4: GENERATE EMBEDDINGS
# ==========================================

print("\nGenerating embeddings...")

vectors = embed_texts([
    chunk["content"] for chunk in all_chunks
])

if len(vectors) != len(all_chunks):
    raise RuntimeError("Chunk and embedding counts do not match.")

if any(len(vector) != 384 for vector in vectors):
    raise RuntimeError("Unexpected embedding dimensions.")

print("Embeddings generated:", len(vectors))
print("Embedding dimensions:", len(vectors[0]))


# ==========================================
# STEP 5: PREVIEW BEFORE DATABASE CHANGES
# ==========================================

print("\n========== OCR CHUNK PREVIEW ==========")

for index, chunk in enumerate(all_chunks):
    content = chunk["content"].lower()

    if any(term in content for term in [
        "hr-204",
        "20 working days",
        "5 working days",
        "human resources",
    ]):
        print(f"\nChunk: {index}")
        print("Page:", chunk["page_number"])
        print(chunk["content"])

print("\n========== END PREVIEW ==========")

print("\nNo database changes have been made yet.")

confirmation = input(
    "\nType REINDEX to replace this document's existing chunks: "
).strip()

if confirmation != "REINDEX":
    print("\nCancelled. Database remains unchanged.")
    sys.exit(0)


# ==========================================
# STEP 6: ATOMIC DATABASE RE-INDEXING
# ==========================================

print("\nRe-indexing document...")

with SessionLocal() as db:
    with db.begin():

        # Lock and re-check the existing document.
        document = db.scalar(
            select(Document)
            .where(Document.id == DOCUMENT_ID)
            .with_for_update()
        )

        if document is None:
            raise RuntimeError("Document no longer exists.")

        if document.file_hash != original_hash:
            raise RuntimeError("Document hash changed. Aborting.")

        # Remove only this document's old chunks.
        db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == DOCUMENT_ID
            )
        )

        # Insert OCR-enhanced chunks and embeddings.
        new_records = [
            DocumentChunk(
                document_id=DOCUMENT_ID,
                content=chunk["content"],
                chunk_index=index,
                page_number=chunk["page_number"],
                embedding=vector,
            )
            for index, (chunk, vector) in enumerate(
                zip(all_chunks, vectors)
            )
        ]

        db.add_all(new_records)
        document.status = "indexed"

# Transaction committed successfully.
print("\nSUCCESS: Document re-indexed.")
print("Document ID preserved:", DOCUMENT_ID)
print("Old chunks:", old_chunks_count)
print("New chunks:", len(all_chunks))
print("Other documents were not modified.")
