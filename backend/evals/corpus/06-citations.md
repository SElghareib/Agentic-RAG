# Citations and evidence

The prompt numbers retrieved chunks as Source 1, Source 2, and so on. The model is instructed to place a source marker immediately after each supported claim.

A regular expression extracts source markers after generation. Valid numbers map to retrieved chunks. Duplicate markers collapse and out-of-range markers are dropped.

Structured citations contain chunk_id, document_id, filename, chunk_index, a 500-character excerpt, hybrid score, and rank. Citations are persisted with assistant messages and emitted during streaming.

Citation mapping does not verify that a passage supports the claim. There is no citation-precision metric or groundedness evaluator.

PDF parsing inserts page labels into extracted text, but page numbers are not promoted into structured citation metadata. The UI links to source text rather than a page anchor.
