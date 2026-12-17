# Atlas Copilot

## Overview

Atlas Copilot is an enterprise support and knowledge copilot designed to ingest support tickets and documents, answer user questions with citations, and eventually perform actions through a team of AI agents.

This project is developed as part of the 20-day Python to Agentic AI program.

## Day 1 - Project Setup

Day 1 focuses on establishing a reproducible Python development environment and creating the initial project structure.

### Technology Stack

- Python
- uv - Python package and environment management
- Ruff - Linting and formatting
- pytest - Automated testing
- Git - Version control

### Project Structure

```text
atlas-project/
├── backend/
│   ├── playground/       # Backend class exercises and demo APIs
│   ├── src/atlas/         # Evolving Atlas Python application
│   └── tests/
├── frontend/
│   ├── playground/       # React class exercises
│   └── src/               # Evolving Atlas React application
├── data/                  # Shared local databases and sample data
├── docs/                  # Class PDFs and project documentation
├── requirements.txt
├── pyproject.toml
├── uv.lock
├── .python-version
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.12 or higher
- uv
- Git
- Visual Studio Code (recommended)

## Installation

Clone the repository:

```bash
git clone https://github.com/maheshkothwal2404/atlas-project.git
cd atlas-project
```

Install uv if it is not already installed:

```bash
py -m pip install uv
```

Create and synchronize the virtual environment:

```bash
uv sync --dev
```

Python package and test configuration stays at the repository root and points
to the source and tests under `backend/`. Alternatively, install dependencies
using pip:

```bash
pip install -r requirements.txt
```
 
Backend model credentials for the Day 5 examples belong in the ignored
`backend/.env`.
The separate `frontend/.env` contains only public Vite configuration
(`VITE_API_URL=/api`); never put API keys or other secrets in frontend
environment variables because Vite exposes them to browser code.

## Run the Application

Check the application version:

```bash
uv run atlas --version
```

Display help:

```bash
uv run atlas --help
```

### Frontend

The React frontend lives in `frontend/`. Install dependencies and start the Vite development server:

```powershell
cd frontend
npm install
npm run dev
```

The Day 8 CORS exercise is available at `http://localhost:5173/playground/day8-cors`.
Start the backend documents API in a second terminal from the repository root:

```powershell
uv sync --dev
uv run uvicorn backend.playground.documents_api:app --reload --port 8000
```

The API starts without cross-origin access so the direct browser request
demonstrates CORS blocking. The Vite `/api` proxy works without CORS. To allow
direct browser requests, restart the API with the exact Vite origin:

```powershell
$env:ATLAS_CORS_ORIGINS = "http://localhost:5173"
uv run uvicorn backend.playground.documents_api:app --reload --port 8000
```

Search sends a JSON `POST` request; with direct access enabled, inspect its
`OPTIONS` preflight in the browser's Network tab.

The typed-client exercise is at `http://localhost:5173/playground/day8-client`.
With the API running, generate the TypeScript schema from its OpenAPI document,
then run the frontend type check:

```powershell
cd frontend
npm run gen:api
npm run typecheck
```

The client uses `openapi-fetch` and the generated `playground/schema.d.ts`.
The exercise buttons demonstrate a successful list request, a missing document
(404), an invalid `limit` (422), and a network error when the API is stopped.

The cache and invalidation exercise is at
`http://localhost:5173/playground/day8-cache`. It uses TanStack Query with a
30-second stale time, skips retries for 4xx responses, and invalidates the
document-list query after adding a document. The API stores documents in
`data/atlas_documents.sqlite3`; created documents remain available after API
restarts. The database is created and seeded with the sample documents on the
first start. Search the library by title, category, or summary, or delete an
individual record with its trash icon; deletions are permanent and persist
across API restarts. Set `ATLAS_DOCUMENTS_DB` to use a different SQLite file
path.

The Day 8 Try it 4 cancellation and recovery exercise is at
`http://localhost:5173/playground/day8-cancel`. It demonstrates cancelling
document requests when switching IDs, a three-second timeout, panel-level
Suspense and error-boundary handling, and retrying after the API returns.

The Day 8 Try it 5 server-streaming demo is
`backend/playground/stream_demo.py`. Run it in another terminal on port 8001:

```powershell
uv run uvicorn backend.playground.stream_demo:app --reload --port 8001
```

In PowerShell, use `curl.exe` to stream the SSE frames as they arrive. Add
`?fail=true` to receive an error event after the first 20 words:

```powershell
curl.exe -N -X POST http://localhost:8001/stream
curl.exe -N -X POST "http://localhost:8001/stream?fail=true"
```

Press Ctrl+C in the curl terminal to disconnect; the server logs cancellation.

The streaming chatbot UI (Try it 6) is at
`http://localhost:5173/playground/day8-stream`. Keep the documents API running
on port 8000, the stream demo on port 8001, and start the frontend as usual;
Vite proxies `/stream-demo` to the SSE server. Enter search terms from a saved
record’s title, category, or summary. Matching document details stream into
the reply. Suggestions appear as you type; select a record ID and press Send
to stream that record’s details. Use Stop to cancel, or enable fail mode to
test partial output and Retry.

The Day 9 routes and guard demo is at
`http://localhost:5173/playground/day9-routes`. Visit the public route, then
choose the private route to see the guard redirect to sign-in. The mock sign-in
returns you to the protected route. This frontend-only example is not
production authentication or authorization.

The Day 9 direct API call exercise is at
`http://localhost:5173/playground/day9-api`. It makes a browser `GET` request
directly to `http://localhost:8002/documents`, without using the Vite proxy.
Start the no-CORS API variant in a separate terminal:

```powershell
uv run uvicorn backend.playground.documents_api:no_cors_app --reload --port 8002
```

The browser is expected to block access to the response because this exercise
intentionally has no CORS middleware and no proxy. Inspect DevTools → Console
or Network to see the request. Existing Day 8 exercises keep their own proxy
and optional CORS setup.

## Run with Docker

Install and start Docker Desktop, then run these commands from the repository
root. Docker Compose builds both images and starts the frontend, documents API,
streaming API, and no-CORS API:

```powershell
docker compose up --build
```

Open the frontend at `http://localhost:5173`. The backend API is at
`http://localhost:8000`, the streaming API is at `http://localhost:8001`, and
the Day 9 direct-call API is at `http://localhost:8002`. The `data/` directory
is mounted into the backend containers, so SQLite data persists on the host.
The Day 9 direct-call exercise intentionally continues to demonstrate the
browser's cross-origin restriction.

Stop the containers with Ctrl+C, then remove them with:

```powershell
docker compose down
```

The backend and frontend images can also be built separately from the
repository root:

```powershell
docker build -f backend/Dockerfile -t atlas-backend .
docker build -f frontend/Dockerfile -t atlas-frontend ./frontend
```

## Run Tests

```bash
uv run pytest
```

## Estimate Token Usage

Estimate the built-in test input and output lengths and tokens without making
an API call or reading `data/support.log`:

```bash
uv run python backend/playground/check_token_consumption.py
```

The sample input/output are defined in the script. Override them with `--query "..."` and `--output-text "..."`. The script uses the selected model's tokenizer. Exact API usage may differ because of prompts, message formatting, and model-side details.

Real model calls made by the Day 5 LLM scripts are also recorded in
`data/api_usage.sqlite3`, in the `api_token_usage` table. Each row stores the
timestamp, task name, model, input/output/total token counts, and outcome; it
never stores the API key, prompt, or response. Streaming calls are recorded
when the stream finishes. If the provider does not return token counts, those
fields remain empty. The database is local and git-ignored.

View grouped totals and the latest calls with:

```powershell
uv run python backend/playground/show_api_usage.py
```

The Day 8 streaming chatbot currently searches the local document database and
does not make an LLM API call, so its activity does not appear in this table.

## Day 11: RAG Exercises

Install the local embedding model dependency, then run Try it 1:

```powershell
uv sync --group rag
uv run --group rag python backend/playground/day11_embed_compare.py
```

On its first run, `all-MiniLM-L6-v2` downloads its model files. The script
embeds the ten sample ticket titles, prints each title's nearest neighbour,
compares normalized cosine similarities with unnormalized dot products, and
checks the example negation pair. It saves both embedding sets and their title
and model metadata to `data/day11_title_embeddings.pkl`. To choose another
output path, pass `--output path/to/embeddings.pkl`.

### Try it 3: Store and filter

Run the Chroma exercise with the same optional RAG dependencies:

```powershell
uv sync --group rag
uv run --group rag python backend/playground/day11_store_filter.py
```

The script builds heading-prefixed chunks, stores them in persistent cosine
and default-L2 Chroma collections under `data/day11_chroma`, and compares
results with and without a `team=hardware` filter. It reuses the collections
and upserts the sample chunks when run again.

### Try it 4: Answer with citations

Run the retrieval, Jinja prompt, structured answer, and citation validation
exercise:

```powershell
uv sync --group rag
uv run --group rag python backend/playground/day11_answer_citations.py
```

The script asks about home VPN drops, an expired password reset link, and an
off-topic Mars question. It reads `ATLAS_LLM_API_KEY` from the ignored
`backend/.env` file or prompts for it without echoing the key. Model calls may
incur charges and are recorded in `data/api_usage.sqlite3`. Answers with no
citation or an invalid source number are replaced by the not-found message.
Citation-number validation confirms that a source exists; it does not prove
the source supports the claim.

## Ask a Model and Measure Usage

Run the interactive script to enter a question and receive a model answer with character lengths and API-reported input/output token usage:

```powershell
uv run python backend/playground/ask_and_measure_tokens.py
```

Add your key to the ignored `backend/.env` file as
`ATLAS_LLM_API_KEY=your-key`, or enter it when prompted (input is hidden).
Optionally set `ATLAS_LLM_MODEL` and `ATLAS_LLM_BASE_URL`; defaults are
`gpt-4o-mini` and OpenAI's API endpoint. This makes a real model API request
and may incur charges.

## Day 5: Prompt Roles and Temperature

Run the standalone example comparing a user-only ticket summary with a system-guided summary, then sample the ticket five times at temperatures 0 and 1.0:

```powershell
uv run python backend/playground/day5_prompt_roles_temperature_solution.py
```

It prints the system-guided call's `finish_reason` and API `usage`. The script
reads `ATLAS_LLM_API_KEY` from `backend/.env` or prompts for it, and each model
call may incur charges.

## Day 5: Streaming and Timing

Stream an approximately 150-word help-desk answer, measuring time to the first non-empty text delta and total response time, then print usage from the final stream chunk:

```powershell
uv run python backend/playground/day5_streaming_timing_solution.py
```

The script loads `ATLAS_LLM_API_KEY` from `backend/.env` or prompts for it. It
makes a real API request and may incur charges.

## Day 5: Cost Logging and Caching

Run the Try it 5 example for ten ticket summaries, JSONL cost logging, pandas cost totals, a two-pass exact-match cache, and a tiny budget refusal:

```powershell
uv run python backend/playground/day5_cost_caching_solution.py
```

The first ten summaries and first cached pass make 20 API calls total; the second cached pass should make none. Calls use temperature zero. Costs are estimates using the example prices in the script; update them to match the provider's current rates. The JSONL log is saved under `data/day5_try5_calls.jsonl`. Running the script may incur charges.

## Code Quality

Check Python code using Ruff:

```bash
uv run ruff check backend
```

Format Python code:

```bash
uv run ruff format backend
```

## Architecture

The initial architecture is intentionally a placeholder.

Future development will introduce:

- API layer
- Document and ticket ingestion
- Domain models
- AI agent orchestration
- Business services
- Knowledge retrieval and citations
- React frontend integration

## License

For educational and project development purposes.
