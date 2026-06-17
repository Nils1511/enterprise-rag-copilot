import os
import json
import csv
import zipfile
import re
import xml.etree.ElementTree as ET
from pypdf import PdfReader
from app.database import get_connection

def extract_pdf_text(path):
    try:
        reader = PdfReader(path)
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                pages.append(text)
        return "\n".join(pages)
    except Exception as e:
        print(f"Error parsing PDF {path}: {e}")
        return ""

def extract_docx_text(path):
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    try:
        with zipfile.ZipFile(path) as z:
            xml_content = z.read('word/document.xml')
            root = ET.fromstring(xml_content)
            
            def get_text(element):
                texts = []
                for node in element.iter(f"{{{ns['w']}}}t"):
                    if node.text:
                        texts.append(node.text)
                return "".join(texts)

            lines = []
            body = root.find(f"{{{ns['w']}}}body")
            if body is None:
                return ""
                
            for child in body:
                tag = child.tag.split('}')[-1]
                if tag == 'p':
                    text = get_text(child)
                    if text:
                        lines.append(text)
                elif tag == 'tbl':
                    lines.append("\n--- Table Start ---")
                    for row in child.iter(f"{{{ns['w']}}}tr"):
                        row_texts = []
                        for cell in row.iter(f"{{{ns['w']}}}tc"):
                            cell_text = " ".join([get_text(p) for p in cell.iter(f"{{{ns['w']}}}p")]).strip()
                            row_texts.append(cell_text)
                        lines.append(" | ".join(row_texts))
                    lines.append("--- Table End ---\n")
            
            return "\n".join(lines)
    except Exception as e:
        print(f"Error parsing DOCX {path}: {e}")
        return ""

def extract_metadata(text, filename):
    metadata = {
        "filename": filename,
        "status": "unknown",
        "version": "1.0",
        "effective_date": "unknown",
        "owner": "unknown"
    }
    
    # Analyze the first 15 lines of text
    lines = text.split('\n')[:15]
    for line in lines:
        line_lower = line.lower()
        if "document status:" in line_lower:
            metadata["status"] = line.split(":", 1)[1].strip()
        elif "status:" in line_lower:
            metadata["status"] = line.split(":", 1)[1].strip()
        elif "version:" in line_lower:
            metadata["version"] = line.split(":", 1)[1].strip()
        elif "effective date:" in line_lower:
            metadata["effective_date"] = line.split(":", 1)[1].strip()
        elif "owner:" in line_lower:
            metadata["owner"] = line.split(":", 1)[1].strip()
            
    # Assign standard normalized values
    status_lower = metadata["status"].lower()
    fn_lower = filename.lower()
    
    if "approved" in status_lower or "approved" in fn_lower:
        metadata["normalized_status"] = "approved"
    elif "legacy" in status_lower or "legacy" in fn_lower:
        metadata["normalized_status"] = "legacy"
    elif "draft" in status_lower or "draft" in fn_lower:
        metadata["normalized_status"] = "draft"
    else:
        metadata["normalized_status"] = "unknown"
        
    # Source Hierarchy Ranks (1 = highest, 5 = lowest)
    if "03_security_policy_v3" in fn_lower or "06_ai_usage_policy_v1" in fn_lower or "01_company_overview" in fn_lower or "05_data_protection_addendum" in fn_lower or "10_pricing" in fn_lower or "11_integration" in fn_lower or "13_release" in fn_lower:
        metadata["hierarchy_rank"] = 1  # Approved current policies
        metadata["hierarchy_name"] = "Approved Current Policy"
    elif "08_previous_rfp" in fn_lower:
        metadata["hierarchy_rank"] = 2  # Approved previous responses
        metadata["hierarchy_name"] = "Approved Previous RFP Response"
    elif "02_product_faq" in fn_lower:
        metadata["hierarchy_rank"] = 3  # Product FAQs
        metadata["hierarchy_name"] = "Product FAQ"
    elif "09_customer_support" in fn_lower:
        metadata["hierarchy_rank"] = 4  # Informal emails
        metadata["hierarchy_name"] = "Informal Support Email"
    elif "04_legacy_security" in fn_lower or "07_ai_usage_policy_v0" in fn_lower or "12_sensitive" in fn_lower:
        metadata["hierarchy_rank"] = 5  # Legacy / Unapproved documents
        metadata["hierarchy_name"] = "Legacy/Draft Policy"
    else:
        metadata["hierarchy_rank"] = 5
        metadata["hierarchy_name"] = "Unknown Source"
        
    return metadata

def chunk_text(text, metadata, chunk_size=800, overlap=100):
    chunks = []
    filename = metadata["filename"]
    
    # Special Handling: If it's a CSV, chunk by rows
    if filename.endswith(".csv"):
        # We parse csv rows
        try:
            reader = csv.DictReader(text.splitlines())
            for idx, row in enumerate(reader):
                # Format the row as a rich description chunk
                row_str = " | ".join([f"{k}: {v}" for k, v in row.items()])
                chunks.append({
                    "text": f"CSV Row {idx+1} in {filename}: {row_str}",
                    "metadata": {**metadata, "type": "csv_row", "row_index": idx+1}
                })
            return chunks
        except Exception as e:
            print(f"Error chunking CSV {filename}: {e}")
            # Fallback to standard chunking
    
    # Table-preserving paragraph splitter
    # If the document has tables, we want to split by paragraphs but make sure table lines are kept together.
    paragraphs = text.split('\n\n')
    current_chunk = []
    current_len = 0
    
    for p in paragraphs:
        p = p.strip()
        if not p:
            continue
            
        p_len = len(p)
        # If a single paragraph is larger than chunk_size, split it into smaller pieces
        if p_len > chunk_size:
            # If we have accumulated text, flush it
            if current_chunk:
                chunks.append({
                    "text": "\n\n".join(current_chunk),
                    "metadata": {**metadata, "type": "paragraph_block"}
                })
                current_chunk = []
                current_len = 0
            
            # Split paragraph by sentences or simple length
            sub_chunks = re.split(r'(?<=[.!?]) +', p)
            sub_accum = []
            sub_len = 0
            for sc in sub_chunks:
                sc_len = len(sc)
                if sub_len + sc_len > chunk_size:
                    if sub_accum:
                        chunks.append({
                            "text": " ".join(sub_accum),
                            "metadata": {**metadata, "type": "paragraph_block_split"}
                        })
                    # Keep some overlap
                    sub_accum = sub_accum[-1:] if len(sub_accum) > 1 else []
                    sub_len = sum(len(x) for x in sub_accum)
                sub_accum.append(sc)
                sub_len += sc_len
            if sub_accum:
                chunks.append({
                    "text": " ".join(sub_accum),
                    "metadata": {**metadata, "type": "paragraph_block_split"}
                })
        else:
            if current_len + p_len > chunk_size:
                chunks.append({
                    "text": "\n\n".join(current_chunk),
                    "metadata": {**metadata, "type": "paragraph_block"}
                })
                # Overlap logic: keep the last paragraph if it is small enough
                if len(current_chunk) > 1 and len(current_chunk[-1]) < overlap:
                    current_chunk = [current_chunk[-1], p]
                else:
                    current_chunk = [p]
                current_len = sum(len(x) for x in current_chunk)
            else:
                current_chunk.append(p)
                current_len += p_len
                
    if current_chunk:
        chunks.append({
            "text": "\n\n".join(current_chunk),
            "metadata": {**metadata, "type": "paragraph_block"}
        })
        
    return chunks

def ingest_file(filepath):
    filename = os.path.basename(filepath)
    ext = os.path.splitext(filename)[1].lower()
    
    text = ""
    if ext == ".pdf":
        text = extract_pdf_text(filepath)
    elif ext == ".docx":
        text = extract_docx_text(filepath)
    elif ext in [".txt", ".md", ".csv"]:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
    else:
        print(f"Skipping unsupported file extension: {ext}")
        return None
        
    if not text.strip():
        print(f"Empty content extracted from {filename}")
        return None
        
    metadata = extract_metadata(text, filename)
    chunks = chunk_text(text, metadata)
    
    # Save document to DB
    doc_id = filename
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT OR REPLACE INTO documents (id, filename, content, metadata)
    VALUES (?, ?, ?, ?);
    """, (doc_id, filename, text, json.dumps(metadata)))
    
    # Delete old chunks for this document
    cursor.execute("DELETE FROM embeddings WHERE document_id = ?;", (doc_id,))
    
    conn.commit()
    conn.close()
    
    return {
        "doc_id": doc_id,
        "metadata": metadata,
        "chunks": chunks
    }
