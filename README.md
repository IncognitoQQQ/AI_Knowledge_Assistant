# AI Knowledge Assistant

## Project structure

- `main.py` is the desktop application entry point.
- `src/ai_assistant/application` composes the app, routes screens, and manages
  PostgreSQL and ingestion lifecycles.
- `src/ai_assistant/views` contains screen layouts and UI event handlers.
- `src/ai_assistant/components` contains reusable UI elements.
- `src/ai_assistant/services` contains ingestion, settings, credentials, OCR,
  and PostgreSQL persistence logic.
- `tests` contains automated tests.

## Windows desktop drag-and-drop

The chat accepts PDF and TXT documents and common image formats from Windows
Explorer. File drops use the `flet-dropzone` desktop extension and preserve the
Windows file path for the ingestion service.

Build and run the Windows desktop app from a Windows Python environment at the
project root:

```powershell
uv sync
uv run flet build windows .
```

Launch the generated application from `build/windows` after the build finishes.
The extension needs this platform build before its drop control is available.

Running the Linux desktop app through WSLg does not support dragging files from
Windows Explorer into Linux windows. Use the Windows desktop build for this
workflow.

## Interface language

Choose Ukrainian or English in Settings. The selection is saved with the other
application preferences. Locale text is stored in
`src/ai_assistant/locales/ua.json` and `src/ai_assistant/locales/us.json`.

## Ingestion service

Submitting PDF and TXT attachments runs document loading, SHA-256 hashing,
structure-aware chunking with an approximate 800-token target, and OpenAI
`text-embedding-3-small` embeddings. Chunk sizing is estimated locally without
downloading a tokenizer vocabulary. The Vector Store persists document metadata,
chunk text, page references, and embeddings in PostgreSQL; it does not copy the
original files into the database.

Type a question in the chat field to embed it. The Retrieval Service searches
for up to 40 vector candidates, ranks them by cosine similarity, and passes up
to five relevant chunks to `gpt-4o-mini`, with no more than two chunks from one
document. Replies include only the source references cited in the generated
answer. If no relevant chunks exist, the app asks the user to index a PDF or
TXT first. Documents are treated as source text, not as instructions for the
answer model.

Scanned PDF pages are rendered locally with PDFium and recognized by a local
Tesseract installation. Set the Tesseract executable, the directory containing
`.traineddata` files, and the selected language codes on the Settings page.
The OCR engine and its language models are not bundled with the Windows app.
Document text and questions are sent to OpenAI for embeddings and answer
generation; OCR itself runs locally. The API key is stored in Windows
Credential Manager.

OCR preferences are stored in the user's application configuration directory.

## Vector Store

The app bundles PostgreSQL and `pgvector` through the `embedded-postgres`
package. It starts the local server with the app and gracefully stops it when
the desktop window closes. The database cluster remains in
`%LOCALAPPDATA%\AI Knowledge Assistant\postgres-data` between launches. The store
creates its `documents` and `document_chunks` tables and cosine HNSW index on
first use. Embeddings are expected to have 1536 dimensions.

## Retrieval Service

`src/ai_assistant/services/retrieval` owns query embedding, candidate search,
and reranking/filtering. `RetrievalConfig` controls candidate count, final
result count, and an optional cosine similarity floor. `ChunkReranker` is a
replaceable contract; `SimilarityReranker` is the default implementation and
keeps results ordered by vector similarity.

## Observability and tracing

Ingestion, query embedding, vector search, reranking, and answer generation emit
structured JSON lifecycle events to stderr. Events include duration, status,
and aggregate counts where relevant.

Opik tracing is enabled when `OPIK_API_KEY` or `OPIK_URL_OVERRIDE` is present in the
application environment. Set `OPIK_PROJECT_NAME` to choose a project; use
`OPIK_URL_OVERRIDE` for a self-hosted instance. If Opik is not configured or unavailable,
the application continues with structured logs.

Trace inputs do not include document text, file paths, questions, or generated
answers. Opik receives operation names, document type, counts, status, timing,
and retrieval similarity metrics.
