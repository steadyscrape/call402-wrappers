---
name: call402
description: >
  Pay and call Call402, a pay-per-call data API (x402 USDC on Base). Use when
  you need company jobs or profiles, hiring summaries, UK company records,
  keyword suggestions, SEO audits, domain expiry, SEC Form D filings, job
  search, PDF-to-markdown, patent search, website screenshots, product prices,
  KeyLedger STR / guest-message / content-calendar / welcome-book tools,
  prediction-market odds, or remote jobs.
---

# Call402 agent skill

Call402 is a pay-per-call HTTP and MCP API operated by SteadyScrape S.R.L. (Costa Rica). This file teaches a coding agent how to discover the live tools, pay with the caller's own wallet, and make a call. It holds no wallet and no keys.

Site: https://call402.dev  
API: https://api.call402.dev  
Terms: https://call402.dev/terms · Privacy: https://call402.dev/privacy · Support: hello@call402.dev

This skill is MIT-licensed, same as the [call402-wrappers](https://github.com/steadyscrape/call402-wrappers) repo it lives in.

## Source of truth (do not invent prices or routes)

Always read these before paying. Prices, routes, and input schemas can change.

- `GET https://api.call402.dev/v1/pricing` — prices, routes, pay-to, asset, network, policy
- `GET https://api.call402.dev/v1/tools` — tool titles, descriptions, input schemas
- `GET https://api.call402.dev/.well-known/x402` — x402 discovery
- MCP: `https://api.call402.dev/mcp`

The table below is a snapshot from those endpoints on 2026-11-29. If it disagrees with a live response, the live response wins. Use the `route` and `accepts` values from the API, not a remembered price.

## How payment works

- Rail: x402 v2, scheme `exact`, settled through the PayAI facilitator (`https://facilitator.payai.network`).
- Asset: USDC on Base mainnet (`eip155:8453`). This is not a testnet (`testnet` is `false` on `/v1/pricing`).
- Amounts are USDC atomic units (6 decimals). `10000` = $0.01. `20000` = $0.02. `30000` = $0.03.
- The caller supplies their own signer / Base wallet that holds a little USDC. Never put a private key in this file, in a skill, or in a repo.
- Flow:
  1. `POST https://api.call402.dev{route}` with a JSON body.
  2. An unpaid call returns **HTTP 402**, `charged: false`, and a `PAYMENT-REQUIRED` header (base64 JSON). The JSON body also includes `accepts`.
  3. Sign those requirements with the caller's wallet. Send the same POST once more with a `PAYMENT-SIGNATURE` header.
  4. A successful paid call returns **HTTP 200** and a `PAYMENT-RESPONSE` (or `X-PAYMENT-RESPONSE`) header with the settlement. Failed, timed-out, or empty results are never settled. Empty or invalid input returns **HTTP 400**, `charged: false`, and is not charged.
- Confirm the `accepts[0]` values before signing: `network` must be `eip155:8453`, `asset` and `payTo` must match `/v1/pricing`, `scheme` must be `exact`. Prefer signing the decoded `PAYMENT-REQUIRED` object, not a hand-built payload.
- Allow up to 120 seconds (`maxTimeoutSeconds`).
- Paid calls return an Ed25519-signed receipt. Verify with `GET https://api.call402.dev/.well-known/receipt-public-key.json` or `POST https://api.call402.dev/v1/receipts/verify`.

Live values from `/v1/pricing` on 2026-11-29 (re-check before paying):

- `pay_to`: `0x14c5049bd8ac5be2017f1913fb2ac146fe5afdd4`
- `asset` (USDC on Base): `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`
- Policy: "Flat price per successful call. Failed, timed-out or empty calls are never settled or debited."

Python packages in this repo (`langchain-call402`, `crewai-call402`) wrap the same REST routes and the same x402 flow. They also hold no keys. Use them if the agent is already in LangChain or CrewAI; otherwise raw HTTP is enough.

## The 32 tools

The live Call402 catalogue is 59 tools + 3 plans, and it includes `facebook_ads_library`. The list below is a 2026-12-02 snapshot of 32 tools.

Snapshot from `GET /v1/tools` and `GET /v1/pricing` on 2026-12-02. Refresh those URLs for current prices and full input schemas.

| Tool | Route | Price (successful call) | Required input |
|---|---|---|---|
| `company_jobs` | `POST /v1/jobs` | $0.01 | `companies` (array, 1 item): career board URL or `platform:slug`, e.g. `["greenhouse:acme"]` or `["https://jobs.lever.co/acme"]`. Optional: `keywords`, `locations`, `remote_only`, `posted_within_days` (1–90), `limit` (1–25, default 20), `include_descriptions`. |
| `company_profile` | `POST /v1/company-profile` | $0.01 | `domain` (e.g. `example.com`). Optional: `pages_per_domain` (1–5, default 3). Company-level facts only; no emails or phones. |
| `hiring_summary` | `POST /v1/hiring-summary` | $0.02 | `company` (name, domain, or career board URL). Optional: `recent_roles` (0–20, default 5). |
| `uk_company` | `POST /v1/uk-company` | $0.01 | `company_number` (e.g. `00445790`) or `name`. Facts only; no officers or personal details. |
| `keyword_suggestions` | `POST /v1/keyword-suggestions` | $0.01 | `keyword`. Optional: `platform` (`google`, `youtube`, `google-shopping`, `amazon`; default `google`), `expand` (default true), `country` (default `us`), `language` (default `en`), `limit` (1–200, default 100). |
| `seo_audit` | `POST /v1/seo-audit` | $0.01 | `url` (one public page). |
| `domain_expiry` | `POST /v1/domain-expiry` | $0.01 | `domain` (e.g. `example.com`). No registrant contact details. |
| `form_d_filings` | `POST /v1/form-d-filings` | $0.02 | Optional `cik`. Omit CIK for the newest EDGAR business day. Optional: `include_amendments` (default false), `limit` (1–10, default 10). No related persons or contact details. |
| `job_search` | `POST /v1/job-search` | $0.02 | `keywords` (array, 1–5), e.g. `["data engineer"]`. Optional: `countries`, `locations`, `remote_only`, `posted_within_days` (1–90), `limit` (1–25, default 20). |
| `pdf_to_markdown` | `POST /v1/pdf-to-markdown` | $0.01 | `url` (direct public PDF URL). Optional: `format` (`markdown` or `text`). Text PDFs only; no OCR. Scanned PDFs come back empty and are not charged. |
| `patent_search` | `POST /v1/patents` | $0.01 | `query` (search) or `patent_number` (details). Optional search filters: `assignee`, `country`, `after`, `before`, `status` (`GRANT` or `APPLICATION`), `sort` (`relevance`, `new`, `old`), `limit` (1–10). |
| `website_screenshot` | `POST /v1/screenshot` | $0.01 | `url`. Optional: `viewport` (`desktop` or `mobile`, default `desktop`). Failed or blocked captures are not charged. Returns PNG as base64. |
| `product_price` | `POST /v1/product-price` | $0.01 | `url` (one public product page). Blocked stores come back free. |
| `agent_readiness` | `POST /v1/agent-readiness` | $0.005 | `url` (one public page). Reports reachability, blocks or login walls, staleness, llms.txt, AI-crawler robots rules, structured data, OpenAPI/MCP paths. Blocked and login-walled results are billed; failed or invalid addresses are free. |
| `geo_page_changes` | `POST /v1/geo-page-changes` | $0.04 | `businessName`, `website`, and `answers` (array of the AI answers you already have: `promptText`, `surface`, `answer`, optional `citations`, `namedBusiness`). Optional: `city`, `region`, `personAliases`. Returns up to five public-page changes; does not re-ask any assistant. |
| `str_profit_calculator` | `POST /v1/str-profit-calculator` | $0.01 | `properties` (up to 5 names) and `year`. Optional: `platform_fees`, `bookings` (max 200), `expenses` (max 300). Spreadsheet math only; no AI and no outside data. Read the live schema for booking/expense fields. |
| `guest_message_script` | `POST /v1/guest-message-script` | $0.01 | `situation`, `script` (1–32), or `section` (`BEFORE THEY BOOK`, `AFTER THEY BOOK`, `DURING THE STAY`, `CHECK-OUT & AFTER`). Optional: `placeholders`, `max_results` (1–10). No match = empty, not charged. |
| `content_calendar` | `POST /v1/content-calendar` | $0.02 | `start_date` (`YYYY-MM-DD`). Optional: `town` or `market`, `placeholders`. Fixed 90-day plan; no AI generation. |
| `welcome_book` | `POST /v1/welcome-book` | $0.01 | Optional property fields (`property_name`, `area_name`, `town_region`, `host_name`, `host_phone`, `host_email`, `address`, `wifi_network`, `wifi_password`, `checkout_time`, `emergency_number`) and `placeholders`. Cabin & lake house edition; unfilled `[brackets]` are left intact. |
| `prediction_markets` | `POST /v1/prediction-markets` | $0.01 | Search by `query`, `category`, `event`, or up to 5 `markets` (link, slug, or id). Optional: `include_closed`, `min_volume`, `closing_within_days`, `sort`, `limit` (1–10, default 5). Up to 10 markets per call. |
| `remote_jobs` | `POST /v1/remote-jobs` | $0.03 | `keywords` (array, 1–2 job-title phrases of at least two words), e.g. `["data engineer"]`. Optional: `exclude_keywords`, `worker_countries`, `regions`, `worker_timezone`, `max_timezone_diff_hours`, `remote_types`, `seniority`, `job_categories`, `posted_within_days` (1–90), `salary_only`, `include_unspecified_eligibility`, `limit` (1–10, default 5). |
| `tiktok_top_ads` | `POST /v1/tiktok-top-ads` | $0.02 | No required input. Optional: `country` (2-letter code, default `US`), `period_days` (7, 30 or 180, default 30), `limit` (1–10, default 10). Public TikTok Creative Center Top Ads only. |
| `building_permits` | `POST /v1/building-permits` | $0.01 | Optional: `cities`, `keywords`, `issued_within_days`, `min_value`, `limit`. Recently issued permits from Toronto, Vancouver, Calgary and Montréal open-data portals. |
| `public_tenders` | `POST /v1/public-tenders` | $0.01 | `keywords` (array). Optional: `sources`, `posted_within_days`, `limit`. Recent public tender notices from official feeds. |
| `pdf_ocr` | `POST /v1/pdf-ocr` | $0.02 | `url` (one public scanned PDF). Optional: `max_pages`, `languages`, `format`. OCR text as markdown or plain text. |
| `bulk_file_download` | `POST /v1/bulk-file-download` | $0.02 | `urls` (up to 5 public file URLs). Returns one ZIP (base64) with a per-file manifest. |
| `apify_store_tracker` | `POST /v1/apify-store` | $0.005 | Optional: `search`, `actors`, `sort_by`, `limit`. Public Apify Store usage, runs, rating and pricing data. |
| `wcag_quick_check` | `POST /v1/wcag-quick-check` | $0.01 | `url` (one public page). Optional: `level`, `viewports`. Automated axe-core WCAG 2.2 A/AA check. |
| `website_clean_text` | `POST /v1/website-clean-text` | $0.005 | `url` (one public page). Optional: `format` (`markdown` or `text`, default `markdown`), `include_links` (default false), `max_chars` (500–100000, default 20000). Main content only; JavaScript-only pages come back `js_required` and are not charged. Billed only when at least 30 words of main text come back. |
| `x402_check` | `POST /v1/x402-check` | $0.005 | `url` (the x402-protected endpoint). Optional: `method` (`auto`, `GET`, `POST`; default `auto`), `body` (JSON, up to 4 KB, never a payment), `facilitator_url`. Grades the unpaid 402 challenge; never signs or pays. Unreachable URLs are not charged. |
| `citation_check` | `POST /v1/citation-check` | $0.01 | `references` (array, 1–10): a DOI, a reference string, or an object with `doi`, `title`, `authors`, `year`, `journal`. Returns verified, mismatch, not_found or exists_unverified per reference. No AI reading of the paper. |
| `cloud_price_compare` | `POST /v1/cloud-price-compare` | $0.03 | `region` (AWS code like `us-east-1` or Azure region like `eastus`). Plus `aws_instance` or `azure_size`, or `vcpu` with `memory_gib`. Optional: `os` (`linux` or `windows`), `arch`, `hours_per_month` (default 730), `include_burstable`. AWS EC2 vs Azure VM on-demand; charged only when both clouds return a price. |

## Worked example: domain expiry (unpaid, then paid)

This uses `POST /v1/domain-expiry` with `{"domain":"example.com"}`. On 2026-11-29 a successful call is $0.01 (atomic `10000`). Confirm on `/v1/pricing` first. The unpaid step costs nothing and is the right first check.

### 1. Discover (free)

```bash
curl -sS https://api.call402.dev/v1/pricing
curl -sS https://api.call402.dev/v1/tools
```

### 2. Unpaid POST — expect HTTP 402, `charged: false`

```bash
curl -sS -D - -X POST https://api.call402.dev/v1/domain-expiry \
  -H 'content-type: application/json' \
  -H 'accept: application/json' \
  -d '{"domain":"example.com"}'
```

You should see status 402, a `PAYMENT-REQUIRED` header, and a JSON body like:

```json
{
  "ok": false,
  "error": "Payment required",
  "code": "payment_required",
  "charged": false,
  "price_usd": "0.010000",
  "x402Version": 2,
  "accepts": [
    {
      "scheme": "exact",
      "network": "eip155:8453",
      "amount": "10000",
      "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
      "payTo": "0x14c5049bd8ac5be2017f1913fb2ac146fe5afdd4",
      "maxTimeoutSeconds": 120,
      "extra": { "name": "USDC", "version": "2" }
    }
  ]
}
```

An empty body (`{}`) returns HTTP 400, `charged: false`, and is not billed (`'domain' is required and must be a non-empty string.`).

### 3. Sign and retry with the caller's wallet

The caller pays. This skill never holds a key. The snippet below matches the wrappers in this repo (tested with `x402[evm]==2.29.0`). Use the caller's own Base wallet; do not hard-code a key.

```python
# pip install "x402[evm]==2.29.0" httpx
# The wallet key stays in the caller's environment, never in this skill.
import os
import httpx
from eth_account import Account
from x402 import x402ClientSync
from x402.http import x402HTTPClientSync
from x402.mechanisms.evm.exact import register_exact_evm_client
from x402.mechanisms.evm.signers import EthAccountSigner
from x402.schemas import PaymentRequired

BASE = "https://api.call402.dev"
account = Account.from_key(os.environ["MY_BASE_WALLET_KEY"])
x402_http = x402HTTPClientSync(
    register_exact_evm_client(x402ClientSync(), EthAccountSigner(account))
)

def pay(payment_required: dict) -> str:
    payload = x402_http.create_payment_payload(PaymentRequired.model_validate(payment_required))
    return x402_http.encode_payment_signature_header(payload)["PAYMENT-SIGNATURE"]

body = {"domain": "example.com"}
with httpx.Client(timeout=120.0, headers={"accept": "application/json"}) as client:
    unpaid = client.post(f"{BASE}/v1/domain-expiry", json=body)
    if unpaid.status_code != 402:
        raise SystemExit(f"expected 402, got {unpaid.status_code}: {unpaid.text}")
    if unpaid.json().get("charged") is not False:
        raise SystemExit("unpaid 402 should not be charged")
    pr = unpaid.json()  # body includes accepts; or decode the PAYMENT-REQUIRED header
    paid = client.post(
        f"{BASE}/v1/domain-expiry",
        json=body,
        headers={"PAYMENT-SIGNATURE": pay(pr)},
    )
    print(paid.status_code, paid.json())
```

Only run step 3 when the caller has approved spending their USDC. A successful result is HTTP 200 plus a payment-response header. If the result is empty or the call fails, it must not settle.

## LangChain / CrewAI shortcut

```bash
pip install langchain-call402
# or: ...#subdirectory=crewai-call402
pip install "x402[evm]==2.29.0"   # only if the tool should pay
```

Pass your `payment_signer` (the `pay` function above) into `get_call402_tools(payment_signer=pay)`. Without a signer, the 402 is raised and nothing is charged. Package READMEs in this repo have the worked examples.

## Drop-in path

Copy this file into the agent's skills folder, keeping the `SKILL.md` name:

- Claude Code: `.claude/skills/call402/SKILL.md`
- Cursor: `.cursor/skills/call402/SKILL.md`
- Codex and similar: the project's agent-skills or custom-instructions folder

Operated by SteadyScrape S.R.L. (Costa Rica).
