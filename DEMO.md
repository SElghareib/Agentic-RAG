# Agentic-RAG — frontend-only demo

This branch is a self-contained product walkthrough. It does not call the FastAPI backend, PostgreSQL, Redis, an LLM provider, or an embedding service. Authentication, documents, conversation history, retrieval responses, and citations are simulated in the browser and persisted in localStorage.

## Run the interface

From the repository root:

```powershell
docker compose up -d --build frontend
```

Open http://localhost:3002. Only the frontend service is required.

For local Node development:

```powershell
cd frontend
npm ci
npm run dev
```

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Owner | admin@nexus.dev | NexusAdmin123! |
| Administrator | operator@nexus.dev | NexusOperator123! |
| Viewer | viewer@nexus.dev | NexusViewer123! |

The sign-in screen also has buttons that fill these credentials.

## What is included

Four sample policy documents, five saved question-and-answer pairs with citations, a live-looking simulated response stream, source inspection, new conversations, local document uploads/deletions, and the API contract reference.

Viewer accounts can inspect shared documents and citations but cannot upload or delete documents. All changes are local to the current browser profile.

## Data boundary

Nothing is sent to a backend. Sample documents and conversation changes are stored under the `agentic-rag.frontend-demo.v1` localStorage key. Clearing that key restores the original fixtures. The API reference is explanatory only; it is not a live endpoint catalogue.
