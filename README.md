# Northstar Enterprise AI Workflow Copilot

A production-ready Enterprise RAG (Retrieval-Augmented Generation) Workflow Copilot built for Northstar Workflow Systems to automate incoming RFP, vendor-diligence, and compliance queries. The system enforces strict document hierarchy rules, logs all operations to an audit trail database, provides a verified answer bank, features an automated evaluation harness, and implements robust Gemini API key rotation.

---

## 🚀 Key Features & Task Implementations

### 1. Multi-Format Ingestion & Hierarchical Chunking
- **Parsing**: Automatically parses PDFs, Word documents (`.docx`), text, markdown, and CSV files.
- **Hierarchical Classification**: Assigns rank authorities (Rank 1 to Rank 5) to source documents:
  - **Rank 1**: Approved Current Policies
  - **Rank 2**: Approved Previous Responses (RFP)
  - **Rank 3**: Product FAQs
  - **Rank 4**: Informal Support Emails
  - **Rank 5**: Legacy/Draft Policies
- **Chunking**: Implements CSV-row parsing and table-preserving text paragraph splitting with overlapping context.

### 2. Hybrid Similarity Retrieval
- **Vector Search**: Computes cosine similarities in SQLite using `gemini-embedding-001` vectors (3072 dimensions).
- **Fallback Keyword Search**: Gracefully falls back to SQL keyword queries if embedding services are unconfigured.
- **Authority Weighting**: Weights chunk similarity scores based on source hierarchy ranks (higher authority documents rank higher in final retrieval).

### 3. Compliance Generation & Safety Filters
- **Model**: Utilizes the high-speed, agentic **`gemini-3.5-flash`** model.
- **Deterministic Schema**: Enforces structured JSON output conforming to strict Pydantic compliance models.
- **Conflict Detection**: Automatically flags contradicting statements between legacy and current documents.
- **Credential Redaction**: Detects and redacts sensitive bank details, API keys, and OAuth tokens.
- **Mandatory Review**: Flags regulatory keywords (e.g., SLAs, data residency, certifications) for manual review.

### 4. Gemini API Key Rotation
- **Rotation Manager**: Thread-safe `GeminiKeyManager` loads multiple keys from `GEMINI_API_KEYS` in `.env`.
- **Fault Tolerance**: If a key hits rate limits (429/503), quota limits (RESOURCE_EXHAUSTED), or auth failures, the system instantly rotates to the next key in the list and retries without crashing or failing the user request.

### 5. Audit Trail & QA Review Queue
- **Execution Log**: Records all queries, retrieved source contexts, costs, latencies, and generated answers.
- **Human-in-the-Loop Review**: Allows reviewers to approve, edit, or reject AI-generated compliance answers.
- **Answer Bank**: Saves approved responses to a reusable Answer Bank database to bypass LLM generation costs on identical future questions.

### 6. RAG Regression Evaluation Harness
- **Self-Testing**: Runs the RAG model against a 25-question visible dataset checking zero-downtime promises, HIPAA certifications, hosting regions, and credential redactions.
- **Reporting**: Compiles row-by-row PASS/FAIL scores and generates evaluation metrics directly on the dashboard.

---

## 🛠️ System Architecture

```mermaid
graph TD
    A[Frontend React + Vite] -->|Queries / Review Requests| B[FastAPI Backend]
    B -->|Ingests Documents| C[(SQLite DB: documents, embeddings)]
    B -->|Log Queries & Reuse QA| D[(SQLite DB: audit_logs, answer_bank)]
    B -->|Check Rate Limits & Rotate| E[GeminiKeyManager]
    E -->|1. Key 0 Failed| F[Gemini API Client]
    E -->|2. Rotate Key| G[Gemini API Client]
    G -->|embed_content / generate_content| H[Google Gemini API]
```

---

## 💻 Tech Stack
- **Backend**: FastAPI, SQLite (with WAL journal mode enabled), Google GenAI SDK, numpy, pydantic, python-dotenv
- **Frontend**: React (Vite), Tailwind CSS, Recharts (system graphs), Lucide React (Icons)
- **AI Models**: `gemini-3.5-flash` (Generation), `gemini-embedding-001` (Embeddings)

---

## 🚀 Setup & Execution

### Prerequisites
- Python 3.10+
- Node.js 18+

### 1. Backend Configuration
1. Navigate to `backend` directory:
   ```bash
   cd backend
   ```
2. Create a virtual environment and install packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a `.env` file in the `backend` folder and define your Gemini API keys:
   ```env
   # Set a comma-separated list of your Gemini API keys for rotation
   GEMINI_API_KEYS=AQ.Ab8RN6JM...,AIzaSyCM...
   ```
4. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

### 2. Frontend Configuration
1. Navigate to `frontend` directory:
   ```bash
   cd ../frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Run the Vite developer server:
   ```bash
   npm run dev
   ```
4. Open the web app at: `http://localhost:5173`

---

## 📸 Screen Previews & Results

Placeholders for screenshots of the running application are defined below:

### 1. Dashboard Overview
Displays key metrics including Total Ingested Documents, Total Queries, Risk Assessment Distribution, and System Latency Profiles.

> [!NOTE]
> *Insert Dashboard Screenshot Here*
>
> ![Dashboard Screenshot](screenshots/dashboard_1.png)

---

### 2. Document Ingestion Tab
Allows drag-and-drop or absolute directory path ingestion of text, docx, pdf, and csv files to compile embeddings and metadata.

> [!NOTE]
> *Insert Ingestion Tab Screenshot Here*
>
> <p align="center">
>   <img src="screenshots/ingestion_1.png" width="49%" alt="Document Ingestion Step 1" />
>   <img src="screenshots/ingestion_2.png" width="49%" alt="Document Ingestion Step 2" />
> </p>

---

### 3. Interactive QA Workspace
The Copilot interface where users ask vendor security questions, visualize hierarchical chunk context, check calculated risk metrics, and trigger review escalation.

> [!NOTE]
> *Insert QA Workspace Screenshot Here*
>
> <p align="center">
>   <img src="screenshots/QA_workspace_1.png" width="49%" alt="QA Workspace Ask" />
>   <img src="screenshots/QA_workspace_2.png" width="49%" alt="QA Workspace Context" />
> </p>

---

### 4. RAG Regression Evaluation Harness
Runs self-evaluation scripts over visible question sets, displaying pass rates and compliance failures (redaction checks, SLA promises, hosting constraints).

> [!NOTE]
> *Insert Evaluation Harness Screenshot Here*
>
> ![Evaluation Harness Screenshot](screenshots/eval_harness_1.png)

---

### 5. Audit Trail & Review Queue
Lists execution history, token costs, individual retrieval/generation latencies, and provides actions to approve or edit responses for the reusable QA bank.

> [!NOTE]
> *Insert Audit Trail Screenshot Here*
>
> ![Audit Trail Screenshot](screenshots/audit_trail.png)
