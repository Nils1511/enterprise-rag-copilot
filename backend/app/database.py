import os
import sqlite3
import json
import numpy as np

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data.db")

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Enable Write-Ahead Log for concurrent read/writes
    cursor.execute("PRAGMA journal_mode=WAL;")
    
    # 1. Documents table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id TEXT PRIMARY KEY,
        filename TEXT NOT NULL,
        content TEXT NOT NULL,
        metadata TEXT NOT NULL, -- JSON string containing version, date, status, etc.
        uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 2. Embeddings table (for vector retrieval)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS embeddings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id TEXT NOT NULL,
        chunk_index INTEGER NOT NULL,
        chunk_text TEXT NOT NULL,
        embedding BLOB NOT NULL, -- Binary float32 array
        FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE
    );
    """)
    
    # 3. Audit Logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        question TEXT NOT NULL,
        retrieved_sources TEXT NOT NULL, -- JSON string of retrieved chunks
        answer TEXT NOT NULL,
        confidence_score REAL NOT NULL,
        risk_level TEXT NOT NULL,
        requires_human_review INTEGER NOT NULL, -- 0 or 1
        reason_for_review TEXT,
        reviewer_action TEXT DEFAULT 'pending', -- pending, approved, edited, rejected
        reviewer_comment TEXT,
        final_answer TEXT,
        model_used TEXT NOT NULL,
        retrieval_latency_ms INTEGER NOT NULL,
        generation_latency_ms INTEGER NOT NULL,
        approximate_cost REAL,
        error_message TEXT,
        warning_message TEXT
    );
    """)
    
    # 4. Answer Bank table (for approved/reusable responses)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS answer_bank (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT NOT NULL UNIQUE,
        approved_answer TEXT NOT NULL,
        approval_date TEXT NOT NULL,
        approved_by TEXT,
        notes TEXT
    );
    """)
    
    # Populate the initial answer bank with approved answers from CSV
    # If the CSV is available, we can parse it and seed it.
    conn.commit()
    conn.close()

# Helper to convert list of floats to numpy bytes
def serialize_embedding(embedding: list[float]) -> bytes:
    return np.array(embedding, dtype=np.float32).tobytes()

# Helper to convert bytes back to numpy array
def deserialize_embedding(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)
