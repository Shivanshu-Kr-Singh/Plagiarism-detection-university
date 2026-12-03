# Plagiarism Detection System for University LMS

> A full-stack, role-based LMS module that catches copied **and disguised** work in student submissions, shows who copied from whom on an interactive graph, and explains every flag.

[![CI](https://github.com/Shivanshu-Kr-Singh/Plagiarism-detection-university/actions/workflows/ci.yml/badge.svg)](https://github.com/Shivanshu-Kr-Singh/Plagiarism-detection-university/actions/workflows/ci.yml)
[![Live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://shivanshu-kr-singh.github.io/Plagiarism-detection-university/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3-06B6D4?logo=tailwindcss&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8-4479A1?logo=mysql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Sentence Transformers](https://img.shields.io/badge/Sentence--Transformers-SBERT-FF6F00)

## Live demo

**[Open the live demo](https://shivanshu-kr-singh.github.io/Plagiarism-detection-university/)**, then press **Explore as instructor**. It is a read-only copy with a mock class of 50 students and one research paper each. You land on the interactive collusion graph: scroll to zoom, drag nodes, move the similarity slider, click a student to read their paper, and click a link to see why it was flagged. Nothing you do is saved.

The page is static, served free from GitHub Pages with no server behind it. The browser replays results recorded from the real engine (the graph at every slider position, all 50 papers and every explanation), so it never sleeps and needs no account. A full container with the live backend is also included (`demo/Dockerfile`). Setup for both is in [demo/README.md](demo/README.md).

## Screenshots

| One-click demo sign-in | Collusion graph at a 55% cut-off |
| :---: | :---: |
| ![Login with the demo card](docs/screenshots/login.png) | ![Interactive collusion graph with four groups](docs/screenshots/collusion-graph.png) |
| **Hover or click a student to light up their links** | **Read the student's paper, with their closest matches** |
| ![A selected student and their neighbourhood](docs/screenshots/student-selected.png) | ![Submission viewer](docs/screenshots/submission-viewer.png) |

**Explain this flag** shows which signals produced a score, measured against what an unrelated pair would score:

![Explanation of a flagged pair](docs/screenshots/explain-flag.png)

<details>
<summary>The same graph at a 30% cut-off (578 links)</summary>

![Dense collusion graph](docs/screenshots/collusion-graph-dense.png)

</details>

## Highlights

- **Hybrid detector:** winnowing fingerprints, AST structure and Sentence-BERT embeddings, with a gate that stops embedding noise from flagging unrelated code.
- **Collusion graph:** Louvain communities, the probable original of each group and the likely copy chain, drawn as an interactive force graph.
- **Explainable scores:** exact Shapley values show which signal raised each flag and by how much.
- **Scales past pairwise:** MinHash LSH and TF-IDF/LSA choose candidate pairs (1,770 comparisons down to 152 on a 60-student test, with every planted copy still found).
- **Secure by default:** bcrypt, JWT, router-level roles, identity from the token and a course-scope check on every object.
- **Concurrency-safe grading:** row-level locks (`FOR UPDATE NOWAIT`) inside transactions.
- **Tested:** 284 backend and 41 frontend tests, CI on every push, and one-command Docker setup.

---

## What it does

Students upload assignments (PDF, DOCX, TXT or source code). When a file arrives, a background job compares it with every earlier submission for the same assignment, stores a similarity score, and renders an HTML report that highlights the shared passages. Instructors and TAs review flagged pairs on a similarity graph, open any submission, ask for an explanation of a flag, grade work and manage courses. Admins manage users and enrollment.

## Why this project is interesting

**Why a hybrid detector?** Each technique fails alone:

| Technique | Catches | Misses |
| --- | --- | --- |
| Fingerprints (k-gram hashing + winnowing) | Copy-paste, light edits, reordered blocks | Paraphrasing, renamed identifiers |
| AST structure | Renamed variables, reformatting, changed comments | Rewritten logic, non-Python code |
| Sentence embeddings | Paraphrased essays | Nothing reliably on code (every program "looks" similar) |

Combining them lets each cover the others' blind spots, and lets the weakest signal (embeddings on code) be gated instead of trusted.

**Why AST analysis instead of string matching for code?** A student can defeat string matching by renaming variables and reformatting. An AST contains only structure (loops, calls, assignments), so those edits change nothing. Identifier names and literals never reach the AST signature.

**Why row-level locking for grading?** Two TAs can open the same submission. Without a lock, the later write silently overwrites the earlier grade. Grading runs inside a transaction and takes `SELECT ... FOR UPDATE NOWAIT` on the submission row. A second grader gets an immediate HTTP 409 instead of waiting on a lock or losing an update. The same pattern guards enrollment, assignment edits and password changes. The repo also includes an interactive demo of lock conflicts (`TransactionDemo`).

## Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + Tailwind)"]
        UI["Role dashboards<br/>Student / TA / Instructor / Admin"]
        GR["Collusion graph<br/>d3-force, zoom, drag, paper viewer"]
        AX["axios interceptor<br/>attaches JWT"]
    end

    subgraph API["FastAPI backend"]
        RBAC["Router-level RBAC + course scope<br/>require_roles, access.py"]
        R["Route modules<br/>auth / admin / instructor / ta / student / graph / explain"]
        BG["Background task<br/>compare new upload with earlier ones"]
    end

    subgraph Engine["Detection engine (backend/core)"]
        EX["extraction + preprocessing"]
        FP["fingerprinting<br/>k-grams + winnowing"]
        AST["ASTComparator<br/>Python structure"]
        SEM["SemanticComparator<br/>SBERT all-MiniLM-L6-v2"]
        SC["Scoring + semantic gate<br/>verdict"]
        GL["Graph layer<br/>MinHash LSH, LSA, Louvain, copy chains"]
        XP["Explainer<br/>exact Shapley values"]
    end

    DB[("MySQL<br/>row-level locks, transactions,<br/>unordered-pair unique key")]
    FS[("File storage<br/>uploads + HTML reports")]

    UI --> AX --> RBAC --> R
    GR --> AX
    R --> DB
    R -- "upload" --> FS
    R -- "enqueue" --> BG
    BG --> EX --> FP --> SC
    EX --> AST --> SC
    EX --> SEM --> SC
    BG --> DB
    BG --> FS
    R -- "graph / explain" --> GL
    R --> XP
    GL --> DB
```

## Technical highlights

### Scoring formula

Source code (Python, where an AST is available):

```
final = min(1, 0.5 × AST + 0.5 × fingerprint + 0.2 × semantic)
```

Other languages (C, C++, Java, JS, ...) have no AST parser, so the AST share moves to the fingerprint:

```
final = min(1, 0.8 × fingerprint + 0.2 × semantic)
```

Prose (PDF, DOCX, TXT):

```
final = 0.7 × semantic + 0.3 × fingerprint
```

Verdicts: `> 0.6` High, `> 0.3` Medium, otherwise Low. Every weight and threshold is a named constant in [`backend/core/config.py`](backend/core/config.py).

The semantic term is a bonus that is clipped to 1.0. Without the clip, identical code would score 120%.

### The semantic gate

Embedding models rate any two programs as moderately similar, because both are "code". To stop that noise from flagging unrelated work, the semantic term is **zeroed when every structural signal is below 0.1** (AST < 0.1 *and* fingerprint < 0.1; for languages without an AST, fingerprint < 0.1). Embeddings can add evidence to a structural match. They cannot create one.

### Fingerprinting

Text is cut into overlapping k-grams (25 characters for code with whitespace removed, 5 words for prose). Each is hashed to 64 bits, and the **winnowing** algorithm keeps the minimum hash in every sliding window ([Schleimer et al., 2003](https://theory.stanford.edu/~aiken/publications/papers/sigmod03.pdf), the idea behind MOSS). Any shared substring longer than the guarantee threshold is certain to produce a shared fingerprint, and the stored set stays small. Only hash values are stored, not positions, so moving a function to another place in the file does not hide a match.

### Code normalization and AST signature

Before comparison, comments are stripped and user-defined identifiers are replaced by a single placeholder, so renaming variables or reordering functions does not change the fingerprints. For Python, the AST signature is a multiset of `(parent node type, child node type)` pairs compared with weighted Jaccard. Plain node-type sets are nearly identical for any two Python programs, while parent-child pairs carry the program's shape.

### Scaling, collusion graphs and explanations

Beyond pairwise scoring, the engine analyses a whole assignment (details, measurements and limits in [UPGRADES.md](UPGRADES.md)):

- **MinHash LSH + TF-IDF/LSA** pick candidate pairs, so large classes do not need every pair compared. On a 60-submission synthetic test this cut 1770 full comparisons to 152 and still found all 6 planted copies.
- **Louvain community detection** groups students whose work is mutually similar. The earliest submission is the probable source, and a maximum spanning tree oriented by timestamp gives the probable copy chain. `GET /api/graph/assignment/{id}/collusion` returns it, and `/network` returns a D3/Cytoscape-ready graph. The instructor dashboard has a **Collusion Graph** tab that draws it and offers an **Explain this flag** button on each link.
- **Exact Shapley explanations** say which signal raised each score and by how much (`POST /api/explain/compare`), so a flag can be defended in a review.
- **Optional deep models** (CodeBERT, a program-dependence-graph network, a Siamese head) are implemented and tested but off by default, because their value on real data is unproven.

### RBAC flow

```
POST /api/login ──► bcrypt verify ──► JWT { sub, username, role, exp }
                                              │
        every other request: Authorization: Bearer <JWT>
                                              │
        app.include_router(router, dependencies=[Depends(require_roles(...))])
                                              │
                    401 no/invalid/expired token   403 wrong role   200 otherwise
```

| Router | Allowed roles |
| --- | --- |
| `/api/admin/*` | Admin |
| `/api/instructor/*` | Instructor, Admin |
| `/api/ta/*` | TA, Instructor, Admin |
| `/api/student/*` | Student, Admin |
| `/api/graph/*`, `/api/explain/*` | TA, Instructor, Admin |

The role requirement is attached to the **router**, not to individual endpoints, so a new endpoint cannot be added without inheriting its router's rule. The React `ProtectedRoute` is only a convenience. The server is the authority.

A role is not enough: an instructor must not read another instructor's course. Two more rules (`backend/api/access.py`) apply on top:

- **Identity comes from the token.** Endpoints that used to trust a `user_id` or `student_id` from the request now use the caller's own ID. A mismatch is a 403. Only an administrator may act for someone else.
- **Course scope.** Every endpoint that takes an assignment, submission, enrollment, report or file checks that the caller teaches, assists in or is enrolled in that course (administrators pass). It covers the graph and explanation endpoints too.

### Security

- Passwords are hashed with **bcrypt** (per-password salt, configurable cost). Accounts that still hold plaintext are upgraded to bcrypt transparently on their next successful login.
- Secrets and credentials come from environment variables (`.env`). The server refuses to issue tokens without a `JWT_SECRET` of at least 32 characters.
- CORS origins are configurable through `CORS_ORIGINS` (defaults to `http://localhost:3000`).
- Login compares against a dummy hash for unknown usernames, so response time does not reveal which usernames exist.
- Uploads are limited to supported extensions. Submitted files are streamed to the browser only from inside the upload directory, and only to administrators and the instructors and TAs of that course.
- A public **read-only mode** (`DEMO_MODE`) refuses every write except sign-in and "explain this flag", so a demo cannot be changed.
- The SQL playground and lock demo are off unless `ENABLE_DEMO_TOOLS=true`. Even then, only admins can run writes and DDL is blocked.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, React Router, Tailwind CSS, axios, d3-force / d3-zoom / d3-drag |
| Backend | FastAPI, Pydantic, PyJWT, bcrypt |
| Database | MySQL 8 (InnoDB transactions, `FOR UPDATE NOWAIT`, triggers, generated columns) |
| Detection | sentence-transformers (`all-MiniLM-L6-v2`), datasketch (MinHash/LSH), scikit-learn (LSA, DBSCAN), NetworkX (Louvain), `ast`, PyMuPDF, python-docx |
| Quality | pytest, Jest and Testing Library, ruff, GitHub Actions |
| Deployment | Docker (multi-stage, non-root), docker-compose, GitHub Pages (static demo) |

## Getting started

### Prerequisites

Python 3.12+, Node.js 18+, MySQL 8 (or Docker).

### 1. Configure environment

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste the output as JWT_SECRET
```

Edit `.env` and set `DB_USER`, `DB_PASSWORD` and `JWT_SECRET`. `.env` is gitignored. No credentials are stored in the source code.

### Option A: Docker (backend + MySQL)

```bash
docker compose up --build
```

The schema in `database/schema.sql` is loaded on first start. The API is at <http://localhost:8000> (docs at `/docs`, health at `/health`). Then run the frontend as in step 4.

### Option B: Local setup

**2. Database**

```bash
mysql -u root -p -e "CREATE DATABASE project_db CHARACTER SET utf8mb4;"
mysql -u root -p project_db < database/schema.sql
```

Use the same `DB_*` values in `.env` as your MySQL account. A dedicated user is better than `root`:

```sql
CREATE USER 'plagiarism_app'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON project_db.* TO 'plagiarism_app'@'localhost';
```

**3. Backend**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt                       # first run downloads the ~90 MB SBERT model
uvicorn api.app:app --reload
```

**4. Frontend**

```bash
cd frontend
npm install
npm start                                              # http://localhost:3000
```

The backend URL defaults to `http://localhost:8000`. To change it, set `REACT_APP_API_URL` (see `frontend/.env.example`) before `npm start` or `npm run build`.

### Demo accounts

The seed data ships with sample users. Their passwords are stored as bcrypt hashes. **For local demos only, change them before deploying anywhere.**

| Role | Username | Password |
| --- | --- | --- |
| Admin | `admin_user` | `admin_hash` |
| Instructor | `prof_mukesh` | `hash_mukesh` |
| TA | `ashwini_ta` | `hash_ashwini` |
| Student | `daksh_student` | `hash_daksh` |

These come from `database/schema.sql`. If you load the 50-student demo class below with `--wipe`, they are replaced by the accounts it creates.

To use the in-app SQL playground and lock demo, set `ENABLE_DEMO_TOOLS=true` in `.env`.

### Demo class: 50 students, one research paper

For a graph with something to look at, `scripts/demo_data/seed_demo.py` fills a running stack with one instructor, one course, one assignment and 50 students who each upload a research paper. Everything goes through the app's own API, so the 1,225 similarity reports are produced by the real engine.

```bash
pip install httpx
docker compose up -d
python scripts/demo_data/seed_demo.py --wipe --yes   # --wipe DELETES all instructors, students and assignments first
```

The papers are generated from five topics. Within a topic, each student copies a different share of an earlier student's sentences and rewords some of them, and each paper blends in vocabulary from a neighbouring topic, so pairwise scores run from about 30% to about 73% instead of falling into two clumps. Moving the slider on the **Collusion Graph** tab takes the graph from a dense network (578 links at 30%) to a few strong pairs (2 links at 70%). The graph is interactive, in the style of Neo4j: scroll to zoom, drag the background to pan, drag a node to move it (double-click to release it), and hover a student to light up their neighbourhood. Click any student, then **See submission**, to read their paper.

Log in as `prof_meera` / `demo-pass-123`. Students are `<firstname>.<lastname>` with the same password, for example `aarav.sharma`.

### Tests and lint

```bash
cd backend
pip install -r requirements-dev.txt     # no PyTorch needed for most tests: the embedding model is mocked
pytest                                   # 284 tests
ruff check .

cd ../frontend
npm test -- --watchAll=false             # 41 tests: graph, replay layer, sign-in, file opening
```

CI (`.github/workflows/ci.yml`) runs ruff and pytest, builds and tests the frontend, and builds the Docker image on every push.

## Deploying the demo

The static demo is published to GitHub Pages by `.github/workflows/deploy-pages.yml` on every push that touches the frontend or `demo/static-data`. One-time setup: Settings, Pages, Source: **GitHub Actions**. To rebuild its recorded data from a local stack run `python scripts/demo_data/export_static_demo.py`. See [demo/README.md](demo/README.md) for the full-container option.

## Repository structure

```
.
├── backend/
│   ├── api/                  # FastAPI app: routers, auth, settings, DB access
│   │   ├── app.py            #   app, CORS, router-level RBAC, read-only demo mode, /health
│   │   ├── security.py       #   bcrypt, JWT, require_roles()
│   │   ├── access.py         #   identity from the token, per-course access checks
│   │   ├── settings.py       #   env-driven configuration
│   │   ├── frontend.py       #   serves the built site in single-container deployments
│   │   └── routes_*.py       #   auth / admin / instructor / ta / student / graph / explain / tools
│   ├── core/                 # Detection engine
│   │   ├── engine.py         #   scoring pipeline, semantic gate, verdicts, batch analysis
│   │   ├── config.py         #   all weights and thresholds
│   │   ├── exceptions.py     #   PlagiarismEngineError hierarchy
│   │   ├── extraction.py, preprocessing.py, shingling.py,
│   │   │   fingerprinting.py, embedding_similarity.py, similarity_metrics.py
│   │   ├── minhash_lsh.py, tfidf_lsa.py, clustering.py     # candidate retrieval
│   │   ├── similarity_graph.py, collusion_detector.py      # graph layer
│   │   ├── explainer.py                                    # Shapley explanations
│   │   └── codebert_similarity.py, siamese_network.py, pdg_gnn.py  # optional deep models
│   ├── code_analysis/        # AST comparator (Python)
│   ├── utils/visualizer.py   # side-by-side HTML report
│   ├── tests/                # pytest suite (model mocked)
│   └── Dockerfile, requirements*.txt, pyproject.toml
├── frontend/
│   └── src/
│       ├── components/       #   ForceGraph (d3), CollusionGraph, report viewer, sidebar
│       ├── pages/            #   Student / TA / Instructor / Admin dashboards, login
│       ├── staticDemo.js     #   replays recorded answers for the GitHub Pages demo
│       └── openFile.js, openReport.js, setupAxios.js, config.js
├── database/schema.sql       # schema, triggers and demo data (UTF-8)
├── demo/
│   ├── Dockerfile            #   one-container demo (site + API + MariaDB + model)
│   ├── static-data/          #   recorded engine answers for the static demo
│   └── snapshot/             #   database dump and papers for the container demo
├── scripts/demo_data/        # paper generator, seeding, export of the demo data
├── docs/screenshots/
├── UPGRADES.md               # every algorithm added, why, and measured behaviour
├── .github/workflows/        # ci.yml, deploy-pages.yml, deploy-demo.yml (optional)
├── docker-compose.yml
├── .env.example
└── LICENSE
```

## Known limitations

- The JWT is kept in `localStorage`, which is exposed to XSS. An HttpOnly cookie would be safer.
- There are no refresh tokens and no rate limiting on login.
- The in-app SQL playground (off by default) lets every role run read-only queries on all tables. Keep `ENABLE_DEMO_TOOLS=false` outside a classroom demo.
- `GET /api/ta/txn/active-locks` and `GET /api/instructor/tas` are not scoped to a course.
- The AST signature supports Python only. Other languages use fingerprints and embeddings.
- Because all identifiers collapse to one placeholder, two programs with the same shape but different variable use look closer than they are. The AST and semantic signals partly offset this.
- The GitHub Pages demo replays recorded results, so only the recorded pairs can be explained and the side-by-side highlighted report is not included. The container demo (`demo/Dockerfile`) computes everything live.
- The mock class is generated with controlled overlap to exercise the graph. Its scores show that the pipeline separates copied from unrelated work; they are not a measure of accuracy on real student submissions.

## Future improvements

1. **Language-agnostic AST** with [tree-sitter](https://tree-sitter.github.io/), so Java, C++ and JavaScript get the same structural signal as Python.
2. **Task queue** (Celery/RQ + Redis) instead of FastAPI background tasks, so the heavy comparison survives restarts and scales across workers.
3. **Close the instructor feedback loop.** Record confirm/reject decisions and use them to train the Siamese head and to re-measure the CodeBERT and GNN calibration on real submissions.
4. **Refresh tokens, an HttpOnly cookie and rate limiting** on login.
5. **Cross-term corpus and web sources**: keep fingerprints of past semesters and optionally check against public repositories.
6. **Richer graph interactions**: highlight a copy chain on the graph, and export a group's evidence as a PDF for a review hearing.

## License

Released under the [MIT License](LICENSE).
