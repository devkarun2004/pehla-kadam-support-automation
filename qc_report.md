# Quality Control & Honesty Audit (`qc_report.md`)

## 1. Automated Assertion Results
| Check | Requirement | Result | Status |
| :--- | :--- | :--- | :---: |
| **Row Count** | Exactly 200 data rows | 200 | PASS |
| **Row Order & IDs** | Original `message_id` order preserved, 0 duplicates, 0 nulls | Exact match (`M001`–`M200`) | PASS |
| **Closed Label Set** | 100% of intents in the 8 allowed labels | 8/8 valid, 0 invalid | PASS |
| **Draft Reply Count** | Exactly 10 non-empty replies, 190 empty | 10 non-empty, 190 empty | PASS |
| **Intent Coverage** | All 8 intents covered in the 10 replies | 8/8 intents covered + 2 edge cases | PASS |
| **Word Limit** | All replies <= 60 words | Max = 30 words | PASS |
| **Zero Emojis** | No emojis in any reply | 0 emojis detected | PASS |
| **STOP Rule** | `stop_messages` reply strictly 1 line | 1 line (`M009`) | PASS |

## 2. Intent Distribution (All 200 Messages)
| Intent | Count | Share (%) |
| :--- | :---: | :---: |
| `price_question` | 34 | 17.0% |
| `stop_messages` | 33 | 16.5% |
| `refund_request` | 26 | 13.0% |
| `login_issue` | 25 | 12.5% |
| `certificate_not_received` | 24 | 12.0% |
| `job_guarantee_question` | 23 | 11.5% |
| `payment_failed` | 19 | 9.5% |
| `course_access` | 16 | 8.0% |
| **Total** | **200** | **100.0%** |

## 3. Ambiguity & Borderline Classification Log
No ground-truth labels were provided, so 100% accuracy is **not** claimed. The following overlapping patterns required explicit disambiguation rules:
* **`module 3 locked even after payment?`** (e.g., `M061`, `M089`, `M091`, `M113`, `M147`, `M177`): Classified as **`course_access`** (not `payment_failed`) because the user is already inside the course and encountering a locked module rather than a failed checkout/debit.
* **`paisa kat gaya but course nahi khula`** (`M010`, `M152`, `M160`) and **`UPI se pay kiya, amount deducted, access nahi mila`** (`M080`, `M137`, `M174`): Classified as **`payment_failed`** (not `course_access`) because money was debited during payment without enrollment completing.
* **`after certificate will companies call me`** (`M022`, `M050`, `M115`, `M123`, `M200`): Classified as **`job_guarantee_question`** (not `certificate_not_received`) because the customer is asking about job/placement outcomes, not a missing certificate.
