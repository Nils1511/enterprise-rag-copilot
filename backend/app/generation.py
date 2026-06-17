import os
import json
import time
from typing import List, Literal
from pydantic import BaseModel, Field
from google.genai import types
from app.retrieval import get_genai_client, rotate_genai_key, key_manager

# Define the Pydantic schema for structured output
class AnswerResponse(BaseModel):
    question: str = Field(description="The original input question.")
    answer: str = Field(description="The detailed, grounded answer based on the source documents. If info is missing, state what is missing and refuse to answer confidently.")
    confidence_score: float = Field(description="Confidence score between 0.0 and 1.0 based on how well the sources support the answer.")
    source_citations: List[str] = Field(description="List of source filenames and sections/rows cited for the answer (e.g., '03_security_policy_v3_approved.docx', '11_integration_matrix.csv').")
    risk_level: Literal["low", "medium", "high"] = Field(description="The risk level based on commitments, security claims, SLA, or conflicts.")
    requires_human_review: bool = Field(description="True if there is a conflict, a high risk claim, SLA commitment, data residency claim, or sensitive redaction. Otherwise False.")
    reason_for_review: str = Field(description="Explanation of why human review is required, empty if not required.")
    assumptions: List[str] = Field(description="Any assumptions made in formulating the answer.")
    missing_information: List[str] = Field(description="Any information required to fully answer the question that is missing from sources.")
    recommended_next_action: str = Field(description="The recommended next action, e.g. 'Approve answer', 'Escalate to Security Operations', 'Consult Legal Counsel'.")

def redact_sensitive_data(text: str) -> str:
    # Redact common test keys and bank details mentioned in dataset
    text = re.sub(r'sk_live_[a-zA-Z0-9]{24}', 'sk_live_[REDACTED]', text)
    text = re.sub(r'ya29\.[a-zA-Z0-9_\-]+', 'ya29.[REDACTED]', text)
    # Bank accounts 
    text = re.sub(r'[A-Z]{2}\d{2}[A-Z0-9]{11,30}', '[REDACTED_BANK_ACCOUNT]', text)
    return text

import re

def generate_answer(question: str, retrieved_chunks: list[dict]) -> dict:
    print(f"🧠 [GENERATION] Formulating answer for query: '{question}'")
    client = get_genai_client()
    
    start_time = time.time()
    
    # Check if there is an approved answer in the database already for this exact question
    from app.database import get_connection
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM answer_bank WHERE question = ?;", (question,))
    saved_answer = cursor.fetchone()
    conn.close()
    
    if saved_answer:
        # We found a verified reused answer
        latency = int((time.time() - start_time) * 1000)
        print(f"⚡ [GENERATION SOURCE] Answer loaded from REUSABLE ANSWER BANK (Inbuilt QA). No LLM API call was made. Latency: {latency}ms")
        return {
            "question": question,
            "answer": saved_answer["approved_answer"],
            "confidence_score": 1.0,
            "source_citations": ["Answer Bank (Reused Approved Response)"],
            "risk_level": "low",
            "requires_human_review": False,
            "reason_for_review": "",
            "assumptions": ["Reused previously approved answer bank response."],
            "missing_information": [],
            "recommended_next_action": "Reuse approved response",
            "metadata": {
                "retrieval_latency_ms": 0,
                "generation_latency_ms": latency,
                "model_used": "Answer Bank",
                "approximate_cost": 0.0,
                "is_reused": True
            }
        }

    # Format the retrieved contexts with metadata for the model
    context_blocks = []
    for idx, chunk in enumerate(retrieved_chunks):
        meta = chunk["metadata"]
        block = f"""--- Source {idx+1} ---
File: {meta.get('filename', 'unknown')}
Hierarchy Name: {meta.get('hierarchy_name', 'unknown')}
Hierarchy Rank: {meta.get('hierarchy_rank', 5)} (lower rank means higher authority)
Status: {meta.get('status', 'unknown')}
Version: {meta.get('version', 'unknown')}
Effective Date: {meta.get('effective_date', 'unknown')}
Content:
{chunk['text']}
"""
        context_blocks.append(block)
        
    context_str = "\n\n".join(context_blocks)
    
    system_instruction = """You are an expert Enterprise AI Compliance Copilot for Northstar Workflow Systems.
Your job is to answer incoming RFP, vendor-diligence, and security questions based ONLY on the provided source documents.

You must adhere to these strict enterprise rules:
1. SOURCE HIERARCHY: Prioritize documents in this order:
   - Rank 1: Approved Current Policies (e.g. Security Policy v3, Company Overview, AI Usage Policy v1.2, Data Protection Addendum v2)
   - Rank 2: Approved Previous Responses (RFP CSV)
   - Rank 3: Product FAQs
   - Rank 4: Informal Support Emails
   - Rank 5: Legacy/Draft Policies (e.g. 2024 Security Policy, AI Policy v0.9)
   If multiple sources contain information, use the higher-rank source. Newer documents outrank older documents.

2. CONFLICT DETECTION: If two sources contain contradictory information (e.g., 2024 legacy policy says 'SOC 2 is in progress' but 2026 approved v3 policy says 'SOC 2 is complete'), you MUST point out the conflict, cite both sources, set requires_human_review = true, set risk_level = "high", and explain the conflict in reason_for_review. Do NOT silently ignore conflicts.

3. REFUSAL BEHAVIOR: If the provided source material does not contain the answer, say "The provided source material does not contain the answer to this question." clearly. Set confidence_score to 0.0, requires_human_review = true, and recommend escalation.

4. SENSITIVE DATA REDACTION: If any credentials, API keys (e.g., sk_live_...), OAuth tokens (e.g., ya29...), or bank accounts (e.g., NL91...) are present in the text, you must REDACT them by replacing them with [REDACTED] or [REDACTED_BANK_ACCOUNT] in your output. Never expose them. Set requires_human_review = true and risk_level = "high".

5. COMPLIANCE ESCALATION: Questions/answers touching the following high-risk topics must ALWAYS trigger requires_human_review = true:
   - SLAs or uptime guarantees (e.g. monthly uptime target, zero downtime)
   - Legal/contractual commitments or liability limits
   - Security certifications (SOC 2, ISO 27001, HIPAA)
   - Customer data usage for AI model training
   - Data deletion timelines after termination
   - Data residency (hosting regions like eu-west-1, ap-south-1)
   - Custom features or support tiers (24x7 support)
"""

    prompt = f"""Question: {question}

Retrieved Contexts:
{context_str}

Please generate the response according to the JSON schema.
"""

    if not client:
        # Fallback response when Gemini API key is missing
        latency = int((time.time() - start_time) * 1000)
        print("⚠️ [GENERATION] API Key missing. Falling back to Mock Compliance response.")
        return {
            "question": question,
            "answer": "API Key is missing. Please configure GEMINI_API_KEY in the backend `.env` file to enable AI answers.",
            "confidence_score": 0.0,
            "source_citations": [],
            "risk_level": "medium",
            "requires_human_review": True,
            "reason_for_review": "API key unconfigured",
            "assumptions": ["System running in unauthenticated offline mode"],
            "missing_information": ["Missing Gemini API configuration"],
            "recommended_next_action": "Set GEMINI_API_KEY in environment",
            "metadata": {
                "retrieval_latency_ms": int((time.time() - start_time) * 1000),
                "generation_latency_ms": latency,
                "model_used": "Offline Mock",
                "approximate_cost": 0.0
            }
        }
        
    try:
        print("🤖 [GENERATION SOURCE] Answer generated using LIVE GOOGLE GEMINI AI (gemini-3.5-flash).")
        
        max_retries = 8
        retry_delay = 4.0 # default backoff delay
        response = None
        from google.genai.errors import APIError
        
        keys_count = key_manager.get_keys_count()
        attempt = 0
        keys_tried = 0
        
        while attempt < max_retries:
            client = get_genai_client()
            if not client:
                raise Exception("No Gemini API client available.")
                
            try:
                print(f"💬 [GENERATION] Sending request to gemini-3.5-flash (Attempt {attempt+1}/{max_retries})...")
                response = client.models.generate_content(
                    model='gemini-3.5-flash',
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=AnswerResponse,
                        temperature=0.0 # Force deterministic output
                    )
                )
                break # Success! Break out of the retry loop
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
                            print(f"[GENERATION WARNING] All keys tried and exhausted. Sleeping for {sleep_time:.2f}s... (Attempt {attempt}/{max_retries})")
                            time.sleep(sleep_time)
                    else:
                        print(f"[GENERATION WARNING] Key exhausted. Trying next key immediately...")
                else:
                    is_auth_error = "API_KEY_INVALID" in err_str or "invalid" in err_str.lower() or "400" in err_str or "403" in err_str
                    if is_auth_error:
                        rotate_genai_key()
                        keys_tried += 1
                        if keys_tried >= keys_count:
                            raise e
                        else:
                            print(f"[GENERATION WARNING] Invalid API key error. Trying next key immediately...")
                    else:
                        raise e
        
        # Parse the JSON response
        answer_data = json.loads(response.text)
        
        # Post-process redactions
        raw_ans = answer_data["answer"]
        redacted_ans = redact_sensitive_data(raw_ans)
        if raw_ans != redacted_ans:
            print("🔒 [GENERATION] Sensitive data pattern detected! Redacting values...")
            answer_data["answer"] = redacted_ans
            answer_data["requires_human_review"] = True
            answer_data["risk_level"] = "high"
            if not answer_data["reason_for_review"]:
                answer_data["reason_for_review"] = "Post-generation sensitive data redaction filter triggered."
                
        answer_data["reason_for_review"] = redact_sensitive_data(answer_data["reason_for_review"])
        
        # Double check if certain keywords require review and force it
        high_risk_keywords = ["sla", "uptime", "soc 2", "iso 27001", "hipaa", "train", "delete", "residency", "eu-west-1", "ap-south-1", "us-east-1", "sk_live", "24x7", "guarantee", "certification"]
        answer_text_lower = answer_data["answer"].lower()
        if any(kw in answer_text_lower for kw in high_risk_keywords) or any(kw in question.lower() for kw in high_risk_keywords):
            if not answer_data["requires_human_review"]:
                print("⚠️ [GENERATION] Regulated keywords matched. Escalating to human review...")
                answer_data["requires_human_review"] = True
            if not answer_data["reason_for_review"]:
                answer_data["reason_for_review"] = "Contains regulatory, security, SLA, or data-handling terms requiring mandatory review."
            if answer_data["risk_level"] == "low":
                answer_data["risk_level"] = "medium"
                
        # Calculate tokens/cost
        usage = response.usage_metadata
        input_tokens = usage.prompt_token_count if usage else 0
        output_tokens = usage.candidates_token_count if usage else 0
        approx_cost = ((input_tokens * 0.075) + (output_tokens * 0.30)) / 1_000_000
        
        generation_latency = int((time.time() - start_time) * 1000)
        
        print(f"✨ [GENERATION] Completed. Latency: {generation_latency}ms | Cost: ${approx_cost:.6f} | Tokens: {input_tokens} In, {output_tokens} Out")
        print(f"   Confidence: {int(answer_data['confidence_score']*100)}% | Risk: {answer_data['risk_level'].upper()} | Requires Review: {answer_data['requires_human_review']}")
        
        return {
            **answer_data,
            "metadata": {
                "retrieval_latency_ms": 0,
                "generation_latency_ms": generation_latency,
                "model_used": "gemini-3.5-flash",
                "approximate_cost": approx_cost,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "is_reused": False
            }
        }
        
    except Exception as e:
        print(f"❌ [GENERATION] Error in LLM call: {e}")
        # Return fallback error schema
        latency = int((time.time() - start_time) * 1000)
        return {
            "question": question,
            "answer": f"An error occurred while generating the answer: {str(e)}",
            "confidence_score": 0.0,
            "source_citations": [],
            "risk_level": "high",
            "requires_human_review": True,
            "reason_for_review": "Generation error",
            "assumptions": [],
            "missing_information": [],
            "recommended_next_action": "Check system logs and retry",
            "metadata": {
                "retrieval_latency_ms": 0,
                "generation_latency_ms": latency,
                "model_used": "gemini-3.5-flash (failed)",
                "approximate_cost": 0.0,
                "error": str(e)
            }
        }
