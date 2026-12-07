# Document ingestion

Upload validation checks the client-declared MIME type, the 50 MB size limit, and empty content. The API computes a SHA-256 hash and checks for duplicates within the organization and the user's visible documents.

The API creates a document with processing status, writes an organization-scoped file, and enqueues a Celery task. The worker parses, chunks, embeds, and stores the document.

PDF parsing uses pypdf. DOCX parsing uses python-docx. Markdown and TXT are read directly with aiofiles. The markdown package is declared but not used by the parser.

Chunking is custom. It tries Markdown headers, then paragraphs, then fixed-size character windows. Defaults are 512 characters and 50 overlap. Overlap applies only to the fixed-size fallback.

The worker replaces old chunks and marks the document ready in one database transaction. Permanent errors fail immediately. Transient errors retry up to three times with exponential backoff.

Deduplication compares ready and processing documents. Failed documents may be uploaded again. There is no database unique constraint preventing simultaneous duplicate uploads.
