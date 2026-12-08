"""
Pehla Kadam - WhatsApp Support Inbox Automation Pipeline
Python 3.10+ | Batched Structured Outputs | Rate-Limit Pacing | Programmatic Guardrails
"""

import os
import re
import json
import time
import logging
from typing import Literal
import pandas as pd
from dotenv import load_dotenv
from pydantic import BaseModel
from google import genai
from google.genai import types

# --- Configuration ---
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

INPUT_PRICE_PER_1M = 0.30
OUTPUT_PRICE_PER_1M = 2.50
USD_TO_INR = 92.72

INPUT_CSV = "support_messages_200.csv"
POLICY_TXT = "reply_policy.txt"
OUT_CSV = "support_inbox_results.csv"
OUT_XLSX = "support_inbox_results.xlsx"

BATCH_SIZE = 20          # 200 messages / 20 = 10 API calls (avoids 15 RPM quota & saves tokens)
MIN_CALL_INTERVAL = 4.5  # Pace requests safely under 15 RPM free-tier limit

ALLOWED_INTENTS = (
    "payment_failed",
    "refund_request",
    "certificate_not_received",
    "login_issue",
    "course_access",
    "price_question",
    "job_guarantee_question",
    "stop_messages",
)

EMOJI_PATTERN = re.compile(
    "[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF"
    "\U0001F1E0-\U0001F1FF\U00002700-\U000027BF\U0001F900-\U0001F9FF]+",
    flags=re.UNICODE,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


# --- Structured Output Schemas ---
class ClassifiedItem(BaseModel):
    message_id: str
    intent: Literal[
        "payment_failed",
        "refund_request",
        "certificate_not_received",
        "login_issue",
        "course_access",
        "price_question",
        "job_guarantee_question",
        "stop_messages",
    ]


class BatchClassificationResponse(BaseModel):
    results: list[ClassifiedItem]


# --- Prompts ---
CLASSIFICATION_SYSTEM_PROMPT = """You are a senior customer support triage classifier for Pehla Kadam.
Classify each WhatsApp message independently into EXACTLY ONE of these 8 intents:
- payment_failed
- refund_request
- certificate_not_received
- login_issue
- course_access
- price_question
- job_guarantee_question
- stop_messages

Disambiguation precedence rules:
1. stop_messages always takes highest priority (opt-out / unsubscribe / stop sending messages).
2. payment_failed vs refund_request: Use payment_failed if checkout/UPI failed, payment is pending, or money was debited without enrollment; use refund_request if the user explicitly asks for a refund or order cancellation after purchase.
3. login_issue vs course_access: Use login_issue for OTP, password reset, login loop, or user-not-found errors; use course_access when logged in but unable to view/unlock course videos, audio, or modules.
4. job_guarantee_question vs certificate_not_received: If the user asks whether companies will call or hire them after getting a certificate, classify as job_guarantee_question.
5. Interpret English, Romanized Hinglish, slang, and typos by underlying intent, not isolated keywords.
Return every input message_id in the exact same order."""

REPLY_SYSTEM_PROMPT_TEMPLATE = """You are a polite, concise WhatsApp support agent for Pehla Kadam.
Follow ONLY the official reply policy below. Do NOT invent troubleshooting steps, SLAs, links, or promises.

OFFICIAL POLICY:
{policy}

STRICT RULES:
- Maximum 60 words.
- Reply in Romanized Hinglish if the customer wrote in Hinglish; reply in English if they wrote in English.
- Zero emojis.
- If intent is stop_messages: confirm unsubscription in EXACTLY ONE LINE, nothing else.
- Output ONLY the reply text."""


# --- Resilient Retry Helper ---
def call_with_retry(fn, max_retries: int = 7, base_delay: float = 3.0):
    for attempt in range(1, max_retries + 1):
        try:
            res = fn()
            time.sleep(MIN_CALL_INTERVAL)
            return res
        except Exception as exc:
            if attempt == max_retries:
                raise
            wait = min(base_delay * (2 ** (attempt - 1)), 45.0)
            logger.warning("API temporary error (attempt %d/%d): %s. Retrying in %.1fs...", attempt, max_retries, exc, wait)
            time.sleep(wait)


# --- Programmatic Guardrails ---
def validate_reply(reply: str, intent: str) -> list[str]:
    errors = []
    text = reply.strip()
    if not text:
        errors.append("Reply is empty.")
    if len(text.split()) > 60:
        errors.append(f"Exceeds 60 words ({len(text.split())} words).")
    if EMOJI_PATTERN.search(text):
        errors.append("Contains emoji.")
    if intent == "stop_messages" and "\n" in text:
        errors.append("STOP reply must be strictly one line.")
    return errors


def select_10_representative_ids(df: pd.DataFrame) -> list[str]:
    selected = []
    for intent in ALLOWED_INTENTS:
        subset = df[df["intent"] == intent]
        if not subset.empty:
            selected.append(subset.iloc[0]["message_id"])
    for _, row in df.iterrows():
        if len(selected) >= 10:
            break
        if row["message_id"] not in selected and any(k in row["message"].lower() for k in ["emi", "debited", "locked", "upi"]):
            selected.append(row["message_id"])
    return selected[:10]


def main():
    if not API_KEY:
        raise EnvironmentError("Missing GEMINI_API_KEY in environment or .env file.")

    df = pd.read_csv(INPUT_CSV)
    with open(POLICY_TXT, "r", encoding="utf-8") as f:
        policy_text = f.read().strip()

    client = genai.Client(api_key=API_KEY)
    total_in_tokens = 0
    total_out_tokens = 0

    # 1. Classify in batches of 20 (only 10 API calls for 200 messages)
    intent_map = {}
    total_batches = (len(df) + BATCH_SIZE - 1) // BATCH_SIZE
    logger.info("Classifying %d messages in %d batches using %s...", len(df), total_batches, MODEL_ID)

    for b_idx in range(total_batches):
        chunk = df.iloc[b_idx * BATCH_SIZE : (b_idx + 1) * BATCH_SIZE]
        payload = [{"message_id": r["message_id"], "message": r["message"]} for _, r in chunk.iterrows()]

        def _classify_batch():
            return client.models.generate_content(
                model=MODEL_ID,
                contents=f"Classify these messages:\n{json.dumps(payload, ensure_ascii=False)}",
                config=types.GenerateContentConfig(
                    system_instruction=CLASSIFICATION_SYSTEM_PROMPT,
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_schema=BatchClassificationResponse,
                ),
            )

        resp = call_with_retry(_classify_batch)
        parsed = BatchClassificationResponse.model_validate_json(resp.text)
        for item in parsed.results:
            intent_map[item.message_id] = item.intent

        if resp.usage_metadata:
            total_in_tokens += resp.usage_metadata.prompt_token_count or 0
            total_out_tokens += resp.usage_metadata.candidates_token_count or 0
        logger.info("Batch %d/%d complete (%d/%d messages classified).", b_idx + 1, total_batches, len(intent_map), len(df))

    df["intent"] = df["message_id"].map(intent_map)
    if df["intent"].isnull().any():
        raise ValueError("Some messages were not classified!")

    # 2. Generate 10 policy-compliant replies (10 API calls)
    selected_ids = set(select_10_representative_ids(df))
    reply_system_prompt = REPLY_SYSTEM_PROMPT_TEMPLATE.format(policy=policy_text)
    draft_replies = []

    logger.info("Generating policy-compliant replies for %d selected messages...", len(selected_ids))
    for _, row in df.iterrows():
        if row["message_id"] not in selected_ids:
            draft_replies.append("")
            continue

        def _reply():
            return client.models.generate_content(
                model=MODEL_ID,
                contents=f"Intent: {row['intent']}\nCustomer message: {row['message']}",
                config=types.GenerateContentConfig(
                    system_instruction=reply_system_prompt,
                    temperature=0.0,
                ),
            )

        resp = call_with_retry(_reply)
        reply_text = resp.text.strip()
        errs = validate_reply(reply_text, row["intent"])
        if errs:
            logger.warning("Guardrail warning on %s: %s", row["message_id"], "; ".join(errs))
        draft_replies.append(reply_text)

        if resp.usage_metadata:
            total_in_tokens += resp.usage_metadata.prompt_token_count or 0
            total_out_tokens += resp.usage_metadata.candidates_token_count or 0

    df["draft_reply"] = draft_replies

    # 3. Export Deliverables
    out_df = df[["message_id", "intent", "draft_reply"]]
    out_df.to_csv(OUT_CSV, index=False, encoding="utf-8")
    out_df.to_excel(OUT_XLSX, index=False, sheet_name="Support_Inbox_Results")

    # 4. Telemetry & Cost Summary
    cost_usd = (total_in_tokens / 1_000_000) * INPUT_PRICE_PER_1M + (total_out_tokens / 1_000_000) * OUTPUT_PRICE_PER_1M
    cost_inr = cost_usd * USD_TO_INR
    logger.info("Done! Saved %s and %s.", OUT_CSV, OUT_XLSX)
    logger.info("Measured Tokens -> Input: %d | Output: %d", total_in_tokens, total_out_tokens)
    logger.info("Measured Cost   -> $%.4f USD (INR %.2f)", cost_usd, cost_inr)


if __name__ == "__main__":
    main()
