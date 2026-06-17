import os
import json
import numpy as np
from google import genai
from google.genai.errors import APIError
from dotenv import load_dotenv
from app.database import get_connection, deserialize_embedding, serialize_embedding
import time
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

import threading

class GeminiKeyManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._keys = []
        self._current_index = 0
        self.load_keys()
        
    def load_keys(self):
        keys_str = os.getenv("GEMINI_API_KEYS")
        if keys_str:
            self._keys = [k.strip() for k in keys_str.split(",") if k.strip()]
        else:
            single_key = os.getenv("GEMINI_API_KEY")
            if single_key:
                self._keys = [single_key]
        self._current_index = 0
        print(f"[KeyManager] Loaded {len(self._keys)} Gemini API keys.")

    def get_client(self):
        with self._lock:
            if not self._keys:
                return None
            key = self._keys[self._current_index]
            masked_key = key[:6] + "..." + key[-6:] if len(key) > 12 else "..."
            print(f"[KeyManager] Using API Key index {self._current_index}: {masked_key}")
            return genai.Client(api_key=key)

    def rotate_key(self):
        with self._lock:
            if not self._keys:
                return
            old_index = self._current_index
            self._current_index = (self._current_index + 1) % len(self._keys)
            print(f"[KeyManager] Key exhausted or failed. Rotating from index {old_index} to {self._current_index}.")

    def get_keys_count(self):
        return len(self._keys)

key_manager = GeminiKeyManager()

def get_genai_client():
    return key_manager.get_client()

def rotate_genai_key():
    key_manager.rotate_key()

def generate_embedding(text: str) -> list[float]:
    import re
    from google.genai.errors import APIError
    
    max_retries = 8
    retry_delay = 4.0 # default backoff delay
    
    keys_count = key_manager.get_keys_count()
    attempt = 0
    keys_tried = 0
    
    while attempt < max_retries:
        client = get_genai_client()
        if not client:
            return [0.0] * 3072
            
        try:
            response = client.models.embed_content(
                model="gemini-embedding-001",
                contents=text
            )
            return response.embeddings[0].values
        except Exception as e:
            err_str = str(e)
            
            is_rate_limit = False
            if isinstance(e, APIError):
                if e.code in (429, 503) or (e.status in ("RESOURCE_EXHAUSTED", "UNAVAILABLE")):
                    is_rate_limit = True
            if not is_rate_limit:
                is_rate_limit = "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "503" in err_str or "UNAVAILABLE" in err_str
                
            if is_rate_limit:
                rotate_genai_key()
                keys_tried += 1
                if keys_tried >= keys_count:
                    keys_tried = 0
                    attempt += 1
                    if attempt < max_retries:
                        sleep_time = retry_delay * (2 ** (attempt - 1))
                        print(f"[RETRIEVAL WARNING] All keys tried and exhausted for embedding. Sleeping for {sleep_time:.2f}s... (Attempt {attempt}/{max_retries})")
                        time.sleep(sleep_time)
                else:
                    print(f"[RETRIEVAL WARNING] Key exhausted for embedding. Trying next key immediately...")
            else:
                is_auth_error = "API_KEY_INVALID" in err_str or "invalid" in err_str.lower() or "400" in err_str or "403" in err_str
                if is_auth_error:
                    rotate_genai_key()
                    keys_tried += 1
                    if keys_tried >= keys_count:
                        print(f"Error generating embedding (auth error on all keys): {e}")
                        return [0.0] * 3072
                    else:
                        print(f"[RETRIEVAL WARNING] Invalid API key error for embedding. Trying next key immediately...")
                else:
                    print(f"Error generating embedding: {e}")
                    return [0.0] * 3072
                    
    return [0.0] * 3072

def store_chunk_embeddings(doc_id: str, chunks: list[dict]):
    conn = get_connection()
    cursor = conn.cursor()
    
    for idx, chunk in enumerate(chunks):
        text = chunk["text"]
        metadata = chunk["metadata"]
        embedding = generate_embedding(text)
        
        embedding_blob = serialize_embedding(embedding)
        
        cursor.execute("""
        INSERT INTO embeddings (document_id, chunk_index, chunk_text, embedding)
        VALUES (?, ?, ?, ?);
        """, (doc_id, idx, text, embedding_blob))
        
    conn.commit()
    conn.close()

def retrieve_relevant_chunks(query: str, top_k: int = 12) -> list[dict]:
    print(f"\n🚀 [RETRIEVAL] Processing query: '{query}'")
    t_start = time.time()
    
    query_emb = generate_embedding(query)
    
    if all(v == 0.0 for v in query_emb):
        # Fallback search if embedding API is unavailable/unconfigured (basic SQL LIKE query)
        print("⚠️ [RETRIEVAL] Embedding failed or unconfigured. Falling back to Keyword Search...")
        return search_keywords_fallback(query, top_k)
        
    query_vector = np.array(query_emb, dtype=np.float32)
    print(f"📡 [RETRIEVAL] Generated query embedding vector (Dimension: {len(query_emb)})")
    
    conn = get_connection()
    cursor = conn.cursor()
    
    # Retrieve all embeddings and documents metadata
    cursor.execute("""
    SELECT e.document_id, e.chunk_index, e.chunk_text, e.embedding, d.metadata
    FROM embeddings e
    JOIN documents d ON e.document_id = d.id;
    """)
    
    rows = cursor.fetchall()
    conn.close()
    
    print(f"🗄️ [RETRIEVAL] Scanning {len(rows)} document chunks in SQLite...")
    
    results = []
    for row in rows:
        db_vector = deserialize_embedding(row["embedding"])
        
        # Calculate cosine similarity
        dot_product = np.dot(query_vector, db_vector)
        norm_q = np.linalg.norm(query_vector)
        norm_db = np.linalg.norm(db_vector)
        
        if norm_q > 0 and norm_db > 0:
            similarity = float(dot_product / (norm_q * norm_db))
        else:
            similarity = 0.0
            
        metadata = json.loads(row["metadata"])
        hierarchy_rank = metadata.get("hierarchy_rank", 5)
        
        # Source Hierarchy weights
        weights = {1: 1.2, 2: 1.0, 3: 0.9, 4: 0.75, 5: 0.5}
        weight = weights.get(hierarchy_rank, 0.5)
        
        adjusted_score = similarity * weight
        
        results.append({
            "document_id": row["document_id"],
            "chunk_index": row["chunk_index"],
            "text": row["chunk_text"],
            "metadata": metadata,
            "similarity_score": similarity,
            "adjusted_score": adjusted_score
        })
        
    # Sort by adjusted score descending
    results.sort(key=lambda x: x["adjusted_score"], reverse=True)
    top_matches = results[:top_k]
    
    print(f"🎯 [RETRIEVAL] Cosine similarity completed in {int((time.time() - t_start)*1000)}ms. Top matches:")
    for idx, match in enumerate(top_matches[:3]):
        meta = match["metadata"]
        print(f"   {idx+1}. File: {match['document_id']} | Raw Score: {match['similarity_score']:.3f} | Adjusted: {match['adjusted_score']:.3f} (Rank {meta['hierarchy_rank']} - {meta['hierarchy_name']})")
        
    return top_matches

def search_keywords_fallback(query: str, top_k: int) -> list[dict]:
    # Extract potential keywords
    keywords = [w.strip().lower() for w in query.split() if len(w) > 3]
    if not keywords:
        keywords = [query.lower()]
        
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
    SELECT e.document_id, e.chunk_index, e.chunk_text, d.metadata
    FROM embeddings e
    JOIN documents d ON e.document_id = d.id;
    """)
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for row in rows:
        text_lower = row["chunk_text"].lower()
        score = 0.0
        for kw in keywords:
            if kw in text_lower:
                score += 1.0
                
        if score > 0:
            metadata = json.loads(row["metadata"])
            hierarchy_rank = metadata.get("hierarchy_rank", 5)
            # Normalize score
            similarity = min(score / len(keywords), 1.0)
            weights = {1: 1.2, 2: 1.0, 3: 0.9, 4: 0.75, 5: 0.5}
            weight = weights.get(hierarchy_rank, 0.5)
            adjusted_score = similarity * weight
            
            results.append({
                "document_id": row["document_id"],
                "chunk_index": row["chunk_index"],
                "text": row["chunk_text"],
                "metadata": metadata,
                "similarity_score": similarity,
                "adjusted_score": adjusted_score
            })
            
    results.sort(key=lambda x: x["adjusted_score"], reverse=True)
    return results[:top_k]
