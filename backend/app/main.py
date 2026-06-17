import os
import time
import json
import csv
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query as FastAPIQuery
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from app.database import init_db, get_connection
from app.ingestion import ingest_file
from app.retrieval import retrieve_relevant_chunks, store_chunk_embeddings
from app.generation import generate_answer
from app.evaluation import run_evaluation_harness

app = FastAPI(title="Northstar Enterprise AI Workflow Copilot API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    question: str
    top_k: Optional[int] = 6

class ReviewRequest(BaseModel):
    action: str # approved, edited, rejected
    comment: Optional[str] = ""
    final_answer: Optional[str] = None

# Startup handler
@app.on_event("startup")
def startup_event():
    init_db()

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "timestamp": time.time()}

@app.get("/api/stats")
def get_dashboard_stats():
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Total Documents
    cursor.execute("SELECT COUNT(*) FROM documents;")
    total_docs = cursor.fetchone()[0]
    
    # 2. Total Audited Questions
    cursor.execute("SELECT COUNT(*) FROM audit_logs;")
    total_queries = cursor.fetchone()[0]
    
    # 3. Review Status breakdown
    cursor.execute("SELECT reviewer_action, COUNT(*) FROM audit_logs GROUP BY reviewer_action;")
    reviews_raw = cursor.fetchall()
    reviews = {r[0]: r[1] for r in reviews_raw}
    
    # 4. Risk Level breakdown
    cursor.execute("SELECT risk_level, COUNT(*) FROM audit_logs GROUP BY risk_level;")
    risks_raw = cursor.fetchall()
    risks = {r[0]: r[1] for r in risks_raw}
    
    # 5. Average Latency
    cursor.execute("SELECT AVG(retrieval_latency_ms), AVG(generation_latency_ms) FROM audit_logs;")
    avg_latencies = cursor.fetchone()
    avg_retrieval = round(avg_latencies[0], 2) if avg_latencies[0] else 0.0
    avg_generation = round(avg_latencies[1], 2) if avg_latencies[1] else 0.0
    
    # 6. Approximate Cost
    cursor.execute("SELECT SUM(approximate_cost) FROM audit_logs;")
    total_cost = round(cursor.fetchone()[0] or 0.0, 4)
    
    # 7. Recent queries (for logs table)
    cursor.execute("""
    SELECT id, timestamp, question, answer, confidence_score, risk_level, requires_human_review, reviewer_action, (retrieval_latency_ms + generation_latency_ms) as total_latency
    FROM audit_logs
    ORDER BY id DESC LIMIT 15;
    """)
    recent_logs = [dict(r) for r in cursor.fetchall()]
    
    conn.close()
    
    return {
        "total_documents": total_docs,
        "total_queries": total_queries,
        "review_status": {
            "pending": reviews.get("pending", 0),
            "approved": reviews.get("approved", 0),
            "edited": reviews.get("edited", 0),
            "rejected": reviews.get("rejected", 0)
        },
        "risk_distribution": {
            "low": risks.get("low", 0),
            "medium": risks.get("medium", 0),
            "high": risks.get("high", 0)
        },
        "avg_retrieval_latency_ms": avg_retrieval,
        "avg_generation_latency_ms": avg_generation,
        "total_cost_usd": total_cost,
        "recent_logs": recent_logs
    }

@app.get("/api/documents")
def get_documents():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, filename, metadata, uploaded_at FROM documents;")
    docs = []
    for r in cursor.fetchall():
        docs.append({
            "id": r["id"],
            "filename": r["filename"],
            "metadata": json.loads(r["metadata"]),
            "uploaded_at": r["uploaded_at"]
        })
    conn.close()
    return docs

@app.post("/api/ingest-directory")
def ingest_directory(directory_path: str = FastAPIQuery(..., description="Absolute path to the directory containing candidate files")):
    if not os.path.exists(directory_path):
        raise HTTPException(status_code=404, detail="Directory not found.")
        
    ingested_files = []
    errors = []
    
    for filename in os.listdir(directory_path):
        filepath = os.path.join(directory_path, filename)
        if os.path.isfile(filepath):
            try:
                # Standard ingestion and chunking
                result = ingest_file(filepath)
                if result:
                    # Generate and store embeddings
                    store_chunk_embeddings(result["doc_id"], result["chunks"])
                    ingested_files.append(filename)
                    
                    # Special Seed: Seed Answer Bank if the file is the previous RFP responses CSV
                    if "08_previous_rfp_responses.csv" in filename:
                        seed_answer_bank_from_csv(filepath)
            except Exception as e:
                errors.append(f"Error ingesting {filename}: {str(e)}")
                
    return {
        "status": "success",
        "ingested_count": len(ingested_files),
        "ingested_files": ingested_files,
        "errors": errors
    }

def seed_answer_bank_from_csv(csv_path):
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                q = row.get("question", "").strip()
                ans = row.get("approved_answer", "").strip()
                date = row.get("approval_date", "").strip()
                notes = row.get("notes", "").strip()
                
                if q and ans:
                    cursor.execute("""
                    INSERT OR IGNORE INTO answer_bank (question, approved_answer, approval_date, approved_by, notes)
                    VALUES (?, ?, ?, ?, ?);
                    """, (q, ans, date, "Seed Process", notes))
        conn.commit()
    except Exception as e:
        print(f"Error seeding answer bank: {e}")
    finally:
        conn.close()

@app.post("/api/query")
def query_copilot(req: QueryRequest):
    t0 = time.time()
    # 1. Retrieve
    chunks = retrieve_relevant_chunks(req.question, top_k=req.top_k)
    retrieval_latency = int((time.time() - t0) * 1000)
    
    # 2. Generate
    t1 = time.time()
    ans = generate_answer(req.question, chunks)
    generation_latency = int((time.time() - t1) * 1000)
    
    ans["metadata"]["retrieval_latency_ms"] = retrieval_latency
    ans["metadata"]["generation_latency_ms"] = generation_latency
    
    # 3. Log to DB (unless it's already a reused answer and we don't want to duplicate logs, but standard practice is to log every query)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO audit_logs (
        timestamp, question, retrieved_sources, answer, confidence_score,
        risk_level, requires_human_review, reason_for_review,
        model_used, retrieval_latency_ms, generation_latency_ms, approximate_cost
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, (
        time.strftime("%Y-%m-%d %H:%M:%S"),
        req.question,
        json.dumps([{"text": c["text"], "doc": c["document_id"]} for c in chunks]) if not ans["metadata"].get("is_reused") else "[]",
        ans["answer"],
        ans["confidence_score"],
        ans["risk_level"],
        1 if ans["requires_human_review"] else 0,
        ans["reason_for_review"],
        ans["metadata"]["model_used"],
        retrieval_latency,
        generation_latency,
        ans["metadata"]["approximate_cost"]
    ))
    conn.commit()
    conn.close()
    
    return {
        **ans,
        "retrieved_sources": [
            {
                "text": c["text"],
                "filename": c["document_id"],
                "hierarchy": c["metadata"].get("hierarchy_name", "Unknown"),
                "score": round(c["similarity_score"], 3),
                "adjusted": round(c["adjusted_score"], 3)
            } for c in chunks
        ] if not ans["metadata"].get("is_reused") else []
    }

@app.get("/api/audit-logs")
def get_audit_logs():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, timestamp, question, retrieved_sources, answer, confidence_score,
           risk_level, requires_human_review, reason_for_review,
           reviewer_action, reviewer_comment, final_answer, model_used,
           retrieval_latency_ms, generation_latency_ms, approximate_cost
    FROM audit_logs
    ORDER BY id DESC;
    """)
    logs = []
    for r in cursor.fetchall():
        log = dict(r)
        try:
            log["retrieved_sources"] = json.loads(r["retrieved_sources"])
        except:
            log["retrieved_sources"] = []
        logs.append(log)
    conn.close()
    return logs

@app.post("/api/audit-logs/{log_id}/review")
def review_audit_log(log_id: int, req: ReviewRequest):
    conn = get_connection()
    cursor = conn.cursor()
    
    # Verify log exists
    cursor.execute("SELECT * FROM audit_logs WHERE id = ?;", (log_id,))
    log = cursor.fetchone()
    if not log:
        conn.close()
        raise HTTPException(status_code=404, detail="Log entry not found.")
        
    final_ans = req.final_answer if req.final_answer else log["answer"]
    
    # Update audit log review
    cursor.execute("""
    UPDATE audit_logs
    SET reviewer_action = ?, reviewer_comment = ?, final_answer = ?
    WHERE id = ?;
    """, (req.action, req.comment, final_ans, log_id))
    
    # If approved or edited, save to reusable Answer Bank
    if req.action in ["approved", "edited"]:
        try:
            cursor.execute("""
            INSERT OR REPLACE INTO answer_bank (question, approved_answer, approval_date, approved_by, notes)
            VALUES (?, ?, ?, ?, ?);
            """, (
                log["question"],
                final_ans,
                time.strftime("%Y-%m-%d"),
                "Human Reviewer",
                f"Approved from audit log #{log_id}. Comment: {req.comment}"
            ))
        except Exception as e:
            print(f"Error saving to Answer Bank: {e}")
            
    conn.commit()
    conn.close()
    return {"status": "success", "message": f"Log #{log_id} reviewed successfully as {req.action}."}

@app.get("/api/answer-bank")
def get_answer_bank():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, question, approved_answer, approval_date, approved_by, notes FROM answer_bank ORDER BY id DESC;")
    bank = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return bank

@app.delete("/api/answer-bank/{bank_id}")
def delete_answer_bank_entry(bank_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM answer_bank WHERE id = ?;", (bank_id,))
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Entry removed from Answer Bank."}

@app.post("/api/batch-process")
def batch_process_questions(file: UploadFile = File(...)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")
        
    try:
        content = file.file.read().decode("utf-8")
        reader = csv.DictReader(content.splitlines())
        rows = list(reader)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse CSV: {str(e)}")
        
    results = []
    
    for idx, row in enumerate(rows):
        question = row.get("question", "")
        if not question:
            continue
            
        if idx > 0:
            time.sleep(4) # Pacing sleep to avoid hitting Gemini API rate limits (15 RPM)
            
        # Run retrieval
        chunks = retrieve_relevant_chunks(question, top_k=6)
        
        # Run generation
        ans = generate_answer(question, chunks)
        
        results.append({
            "index": idx + 1,
            "question": question,
            "answer": ans["answer"],
            "confidence_score": ans["confidence_score"],
            "risk_level": ans["risk_level"],
            "requires_human_review": ans["requires_human_review"],
            "reason_for_review": ans["reason_for_review"],
            "source_citations": ", ".join(ans["source_citations"])
        })
        
    return {
        "status": "success",
        "processed_count": len(results),
        "results": results
    }

@app.post("/api/run-evaluation")
def run_evaluation(dataset_path: str = FastAPIQuery(..., description="Path to the question set CSV"),
                   report_path: str = FastAPIQuery(..., description="Path where the report CSV will be written")):
    try:
        summary = run_evaluation_harness(dataset_path, report_path)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")

@app.get("/api/evaluation-results")
def get_evaluation_results(report_path: str = FastAPIQuery(..., description="Path to the report CSV")):
    json_path = report_path.replace(".csv", ".json")
    if not os.path.exists(json_path):
        raise HTTPException(status_code=404, detail="Evaluation results not found. Please run the evaluation first.")
        
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    return data
