# API Cost Analysis — Pehla Kadam WhatsApp Support Automation

## 1. Model & Verified Pricing
* **Model ID:** `gemini-3.5-flash-lite` (Google Gemini API)
* **Input Token Price:** $0.30 per 1,000,000 tokens
* **Output Token Price:** $2.50 per 1,000,000 tokens
* **Exchange Rate:** 1 USD = ₹92.72 INR (live spot rate: 92.71795 on Dec 7, 2026)

## 2. Measured Execution Results (200 Messages + 10 Replies)
Executed locally via `workflow.py` (batched 20 messages per classification call):
* **Measured Input Tokens (200 cls + 10 replies):** 12,131 tokens
* **Measured Output Tokens (200 cls + 10 replies):** 5,953 tokens
* **Measured Total Cost (200 messages):** **$0.0185 USD (₹1.72 INR)**

## 3. Cost Breakdown Scaled to 1,000 Messages

| Metric | Scenario A: This Workflow (1,000 Cls + 50 Replies / 5% Rate — 5x Measured) | Scenario B: Full Production (1,000 Cls + 1,000 Replies / 100% Rate — Estimated) |
| :--- | :---: | :---: |
| **Total Input Tokens** | 60,655 *(measured 5x)* | 374,155 *(hybrid estimate)* |
| **Total Output Tokens** | 29,765 *(measured 5x)* | 82,015 *(hybrid estimate)* |
| **Input Cost (USD)** | $0.0182 | $0.1122 |
| **Output Cost (USD)** | $0.0744 | $0.2050 |
| **Total Cost per 1,000 Messages (USD)** | **$0.0926** | **$0.3173** |
| **Total Cost per 1,000 Messages (INR)** | **₹8.59** | **₹29.42** |

## 4. Cost Optimization Note
Batching 20 messages per API call reduced Scenario A input tokens by ~79% compared to single-message calls (60,655 vs. 287,550 tokens) by avoiding repeated system prompt overhead. Enabling **Context Caching** or the **Gemini Batch API** (50% token discount) reduces Scenario B costs further to **~$0.16 USD (~₹15 INR) per 1,000 messages**.
