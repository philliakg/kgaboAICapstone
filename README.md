# ZAIO Knowledge Assistant (AI Capstone Project)

A Retrieval-Augmented Generation (RAG) assistant that answers questions using
**two knowledge sources**:

- 📄 the **Student Handbook** (*March 2026 Fullstack AI Engineer Bootcamp handbook.pdf*)
- 🌐 the **ZAIO website** (https://www.zaio.io), crawled and cleaned

For every question it searches both sources, gives the most relevant chunks to
an LLM (Claude, ChatGPT or Gemini), and returns the answer plus the source it
came from: either `Student Handbook - Page 18` or a `https://www.zaio.io/...`
URL. If neither source has the answer, it replies:

> I could not find that information in the available knowledge base.

An **n8n workflow** gives users a chat window that sends their question to the
API and shows the answer (and can forward it to Discord).

> **Note:** this project is deliberately written the way a first-time Python
> developer would write it. It works and all tests pass, but it contains
> typical beginner mistakes, listed at the bottom of this file.


## Tools used (and why)

| Part | Tool | Why |
|---|---|---|
| Language | Python 3.10+ | Same as the RAG assignment, huge AI ecosystem |
| Read PDF | `pypdf` | Pure Python, no extra installs |
| Crawl website | `requests` + `beautifulsoup4` | zaio.io is server-rendered (Next.js), so the HTML already contains the text. No headless browser (Puppeteer/Playwright) needed: faster, simpler, nothing extra to install |
| Embeddings | `sentence-transformers` (`all-MiniLM-L6-v2`) | Free, runs locally, no API key |
| Vector database | `chromadb` | Saves to a folder, stores text + metadata (source, page, URL) together, can filter by source |
| LLM | Claude (`anthropic`), ChatGPT (`openai`) or Gemini (`google-genai`) | Picked with `LLM_PROVIDER` in `.env`; Claude `claude-opus-5-5` is the default |
| API | `fastapi` + `uvicorn` | JSON in/out, auto docs at `/docs`, easy to test |
| Automation | n8n | Chat interface + forwarding to other apps without code |
| Tests | `pytest` | Standard Python test runner |

**Recommended stack:** Python + requests/BeautifulSoup + Sentence Transformers +
ChromaDB + FastAPI + n8n. Puppeteer is a JavaScript tool and is only needed for
sites that build their content with JavaScript in the browser; zaio.io doesn't.
LangChain was not used: each step is short enough to write by hand, which
makes it easier to understand and explain.

## How it works

```
ONE TIME
  src/crawl.py   zaio.io --> 40 pages --> remove menus/headers/footers --> data/website_pages.json
  src/ingest.py  handbook PDF (24 pages) + website pages
                 --> 500-character chunks (61 handbook + 614 website)
                 --> embeddings --> ChromaDB "knowledge_base" (vectorstore/)
                     metadata: source = Handbook/Website, page, url

EVERY QUESTION (src/retrieve.py, via POST /ask in main.py)
  question --> embedding --> top 3 handbook chunks + top 3 website chunks
           --> best match too far away? --> "I could not find that information..."
           --> prompt with numbered sources --> LLM --> answer + "SOURCE: n"
           --> {"answer": "...", "source": "Student Handbook - Page 7" or "https://www.zaio.io/..."}
```

The handbook and website are searched **separately** (3 results each) because
the website has 10 times more chunks; searching everything together pushed
handbook answers out of the results.

## Project structure

```
AI Capstone Project/
├── .venv/                       # virtual environment (created by you)
├── data/
│   ├── March 2026 Fullstack AI Engineer Bootcamp handbook.pdf
│   └── website_pages.json       # created by src/crawl.py
├── src/
│   ├── testing/
│   │   ├── test_api.py          # unit tests for the API
│   │   ├── test_auth.py         # unit tests for LLM_PROVIDER and the API keys
│   │   ├── test_crawl.py        # unit tests for the crawler and HTML cleaning
│   │   ├── test_ingest.py       # unit tests for chunking and metadata
│   │   ├── test_retrieve.py     # unit tests for search, sources and refusals
│   │   └── run_questions.py     # Part 4: asks 15 questions, writes test_results.md
│   ├── crawl.py                 # Part 1: crawl + clean the ZAIO website
│   ├── ingest.py                # Part 1: chunks + embeddings + ChromaDB for both sources
│   └── retrieve.py              # Part 2: search both sources + ask the LLM
├── n8n/
│   └── zaio_assistant_workflow.json   # Part 5: import into n8n
├── vectorstore/                 # the ChromaDB database (created by src/ingest.py)
├── .env.example                 # settings template, no keys (safe to upload)
├── .env                         # your settings + API key (never upload)
├── .gitignore
├── main.py                      # Part 3: FastAPI app with POST /ask and a web page
├── test_results.md              # Part 4 results
├── requirements.txt
├── REQUIREMENTS.md              # assignment requirements -> code checklist
└── README.md
```

**Always run commands from the project folder** (the one with `main.py`).

## Setup (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

(Command Prompt: `.venv\Scripts\activate.bat`. macOS/Linux:
`source .venv/bin/activate` and `cp .env.example .env`.)

Open `.env`, choose the LLM and paste its key:

| `LLM_PROVIDER` | Key | Default model | Get a key |
|---|---|---|---|
| `claude` (default) | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | https://platform.claude.com → Settings → API keys (add credit under Billing) |
| `openai` | `OPENAI_API_KEY` | `gpt-5-nano` | https://platform.openai.com/api-keys |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.8-flash` | https://aistudio.google.com/apikey (free tier) |

Without a working key (or without credit) the app still runs: it skips the LLM
and returns the best matching text.

## Run

```powershell
python src/crawl.py        # 1. crawl zaio.io (about 1 minute, 40 pages)
python src/ingest.py       # 2. build the vector database
python -m uvicorn main:app --reload  # 3. start the API
```

Open http://127.0.0.1:8000 (simple web page) or http://127.0.0.1:8000/docs.

If port 8000 is taken by another program, add `--port 8001` and use 8001
everywhere (including the n8n workflow URL).

## API

### `POST /ask`

```json
{ "question": "What courses does ZAIO offer?" }
```

Responses (200):

```json
{ "answer": "...", "source": "https://www.zaio.io/programmes" }
{ "answer": "...", "source": "Student Handbook - Page 18" }
{ "answer": "I could not find that information in the available knowledge base.", "source": "Not found" }
```

Invalid requests return JSON errors: `400` for invalid JSON, a non-object
body, a missing/non-text/empty `question`; `500 {"error": "Something went wrong"}`
for server errors.

## Tests

```powershell
python -m pytest -v                    # 65 unit tests, no API key or internet needed
python src/testing/run_questions.py    # Part 4, the API must be running
```

`run_questions.py` asks 5 handbook questions, 5 website questions and 5
questions neither source can answer, then writes
[test_results.md](test_results.md) with the question, retrieved source and
generated answer for each, plus a summary table.

The current `test_results.md` was generated **without an LLM** (the Claude
account had no credit), so answers are the best matching text: 14 of 15 came
from the expected source and all 5 unanswerable questions were refused. Add
credit or another provider's key and run it again for written answers.

## n8n workflow (Part 5)

[n8n/zaio_assistant_workflow.json](n8n/zaio_assistant_workflow.json):

```
When chat message received --> Ask RAG API --> Format Reply   (shown in the chat)
                                     \-------> Send to Discord (optional, disabled)
```

1. Start the API (`uvicorn main:app`) and n8n (`npx n8n`, http://localhost:5678).
2. In n8n: **Workflows → Create → ⋯ → Import from File** → choose the JSON file.
3. Click **Open chat** (or activate the workflow and open the public chat URL)
   and ask a question.
4. Optional: create a Discord webhook (channel settings → Integrations →
   Webhooks), paste its URL into **Send to Discord**, and enable that node.

The workflow calls `http://127.0.0.1:8000/ask`, **not** `localhost`: n8n
(Node.js) turns `localhost` into the IPv6 address `::1`, but uvicorn only
listens on `127.0.0.1`, so `localhost` gives "connection refused". If n8n runs
in Docker, use `http://host.docker.internal:8000/ask` and start uvicorn with
`--host 0.0.0.0`.

Tested with n8n 2.47.7: handbook and website questions return the answer and
source in the chat, unanswerable questions return the refusal, and an empty
question returns "Sorry, something went wrong: Question is empty".

