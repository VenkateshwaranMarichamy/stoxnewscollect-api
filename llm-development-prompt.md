You are a **Senior Python Backend Engineer and System Designer**.

add **production-grade Python service**  in existing service classifying events, extracting structured data, resolving stock IDs, and pushing events to an external API.

---

# 🎯 Objective

Create an end-to-end pipeline:

1. Read news from `news_staging` table
2. Parse structured JSON (e.g., stocks_to_watch, bulk_deals)
3. Split into atomic events
4. Classify each event (rule-based + LLM)
5. Extract structured fields using LLM
6. Resolve stock_id from ticker table
7. Build API payload
8. Call external event ingestion API



# 🧩 Phase 1: Input Processing

## Source:

Schema.Table: stoxscoop_dev.news_staging  (Always use schema.table)

Example content:
{
"stocks_to_watch": {...},
"bulk_deals": {...}
}

## Task:

* Flatten JSON into atomic records:

  * stock_name
  * text_content
  * source_url
  * category (stocks_to_watch / bulk_deals)

Sample data:
{"stocks_to_watch": {"Larsen & Toubro": "The company has executed a Share Purchase Agreement with Hyderabad Metro Rail, a Government of Telangana enterprise, for the disposal of its entire shareholding in its subsidiary, L&T Metro Rail (Hyderabad) Limited, for Rs 1,461.47 crore.", "Brigade Enterprises": "Brigade Group has announced a strategic partnership with Bain Capital to develop a 2 million sq ft premium mixed-use project in Whitefield, Bengaluru. The project will be developed through a 50:50 joint venture between the two partners, with a total project investment of approximately Rs 2,200 crore. It will be built on an approximately 11-acre land parcel.", "Puravankara": "The company’s subsidiary, Starworth Infrastructure & Construction, has received a Letter of Intent for the execution of civil, structural, waterproofing, finishing, and allied works for a residential project—Nature’s Nest—in Bengaluru, awarded by NPS Developers, for an approximate contract value of Rs 144.45 crore.", "Federal Bank": "The board has approved the appointment of Manikandan M as Chief Financial Officer and Key Managerial Personnel of the bank, effective May 1. He is currently working as Deputy Vice President-II and Head – Financial.", "Indian Hume Pipe Company": "The company has received a Letter of Acceptance with an order value of Rs 458.69 crore from the Public Health & Municipal Engineering Department, Hyderabad, Telangana, for the execution of work under a water supply improvement scheme in the Greater Warangal Municipal Corporation under UIDF funding."}, "bulk_deals": {"Emcure Pharmaceuticals": "Norges Bank, on account of the Government Pension Fund Global, has acquired 18 lakh shares (a 0.9 percent stake) in Emcure Pharmaceuticals for Rs 289.47 crore from BC Investments IV, an affiliate of US-based private investment firm Bain Capital. The transaction price was Rs 1,608.2 per share. BC Investments IV held a 3.87 percent stake in Emcure as of March 2026.", "Accretion Pharmaceuticals": "Unicorn Fund has bought 67,200 equity shares in Accretion Pharmaceuticals for Rs 68.94 lakh at Rs 102.6 per share.", "SG Finserve": "Promoter entity S Gupta Holding Private Limited has bought 3.75 lakh shares (a 0.56 percent stake) in SG Finserve for Rs 21.15 crore at Rs 564.15 per share."}}

stock name as key and content as value

news staging table structure
CREATE TABLE IF NOT EXISTS stoxscoop_dev.news_staging
(
    id bigint NOT NULL DEFAULT nextval('stoxscoop.news_staging_id_seq'::regclass),
    url text COLLATE pg_catalog."default" NOT NULL,
    source character varying(100) COLLATE pg_catalog."default" NOT NULL,
    title text COLLATE pg_catalog."default" NOT NULL,
    published_date timestamp with time zone,
    content text COLLATE pg_catalog."default" NOT NULL,
    raw_html text COLLATE pg_catalog."default",
    extracted_stocks jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamp with time zone NOT NULL DEFAULT now(),
    CONSTRAINT news_staging_pkey PRIMARY KEY (id),
    CONSTRAINT news_staging_url_key UNIQUE (url)
)

---

# 🧠 Phase 2: Classification

## Strategy:

1. Rule-based first
2. LLM fallback (via Ollama API)

## Output:

{
"event_type": "...",
"event_subtype": "...",
"confidence": 0.0
}

## Supported Types:

event_type,event_subtype
business,contract
business,order_win
business,capex
business,jv_partnership
business,new_product
business,expansion
business,plant_commissioning
business,divestiture
business,sales_initiative
corporate_action,dividend
corporate_action,bonus
corporate_action,split
corporate_action,rights_issue
corporate_action,buyback
corporate_action,merger
corporate_action,demerger
corporate_action,open_offer
corporate_action,acquisition
credit_rating,upgrade
credit_rating,downgrade
credit_rating,watch_positive
credit_rating,watch_negative
credit_rating,affirmed
credit_rating,withdrawn
disclosure,bulk_deal
disclosure,block_deal
disclosure,shareholding_change
disclosure,superinvestor_buy
disclosure,superinvestor_sell
disclosure,mutual_fund_change
financials,quarterly_results
financials,annual_results
financials,provisional_numbers
financials,restatement
financials,guidance_upgrade
financials,guidance_downgrade
financials,guidance_maintained
fundraising,qip
fundraising,preferential_allotment
fundraising,ncd
fundraising,bond
fundraising,ipo
fundraising,fpo
fundraising,private_placement
fundraising,debt_repayment
governance,board_appointment
governance,board_resignation
governance,auditor_appointment
governance,auditor_resignation
governance,sebi_action
governance,regulatory_notice
governance,agm
governance,egm
insider,insider_buy
insider,insider_sell
insider,pledge
insider,pledge_release
insider,acquisition
insider,esop_exercise
legal,court_order
legal,arbitration
legal,tax_demand
legal,ibc_filing
legal,penalty
legal,notice
legal,settlement
---

# 🤖 Phase 3: Extraction (LLM)

## Only for relevant event types

below are the table of each event details just for reference to extract the field needed from news :
CREATE TABLE IF NOT EXISTS stoxscoop_dev.business_event_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.business_event_details_id_seq'::regclass),
    event_id integer NOT NULL,
    contract_type contract_type_enum,
    client_name character varying(255) COLLATE pg_catalog."default",
    client_sector character varying(100) COLLATE pg_catalog."default",
    contract_value numeric(18,2),
    capex_amount numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    duration_years numeric(5,1),
    geography character varying(100) COLLATE pg_catalog."default",
    project_name character varying(255) COLLATE pg_catalog."default",
    expected_completion date,
    jv_partner character varying(255) COLLATE pg_catalog."default",
    ownership_pct numeric(5,2),
    is_repeat_order boolean DEFAULT false,
    description text COLLATE pg_catalog."default",
    campaign_name character varying(50) COLLATE pg_catalog."default",
    target_revenue numeric(18,2),
    target_timeline character varying(50) COLLATE pg_catalog."default",
    product_name character varying(100) COLLATE pg_catalog."default",
    target_geography character varying(255) COLLATE pg_catalog."default",
    target_segment character varying(255) COLLATE pg_catalog."default",
    CONSTRAINT business_event_details_pkey PRIMARY KEY (id),
    CONSTRAINT business_event_details_event_id_key UNIQUE (event_id)
)

CREATE TABLE IF NOT EXISTS stoxscoop_dev.corporate_action_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.corporate_action_details_id_seq'::regclass),
    event_id integer NOT NULL,
    record_date date,
    effective_date date,
    ratio character varying(30) COLLATE pg_catalog."default",
    amount_per_share numeric(18,4),
    total_size numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    target_company character varying(255) COLLATE pg_catalog."default",
    swap_ratio character varying(30) COLLATE pg_catalog."default",
    offer_price numeric(18,2),
    description text COLLATE pg_catalog."default",
    stake_acquired_pct numeric(5,2),
    resulting_stake_pct numeric(5,2),
    shares_transacted bigint,
    CONSTRAINT corporate_action_details_pkey PRIMARY KEY (id),
    CONSTRAINT corporate_action_details_event_id_key UNIQUE (event_id)
)

CREATE TABLE IF NOT EXISTS stoxscoop_dev.credit_rating_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.credit_rating_details_id_seq'::regclass),
    event_id integer NOT NULL,
    agency rating_agency_enum NOT NULL,
    instrument_type character varying(100) COLLATE pg_catalog."default",
    instrument_name character varying(255) COLLATE pg_catalog."default",
    rating_before character varying(20) COLLATE pg_catalog."default",
    rating_after character varying(20) COLLATE pg_catalog."default",
    outlook_before character varying(20) COLLATE pg_catalog."default",
    outlook_after character varying(20) COLLATE pg_catalog."default",
    rated_amount numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    rationale text COLLATE pg_catalog."default",
    rating_date date,
    description text COLLATE pg_catalog."default",
    CONSTRAINT credit_rating_details_pkey PRIMARY KEY (id),
    CONSTRAINT credit_rating_details_event_id_key UNIQUE (event_id)
)


CREATE TABLE IF NOT EXISTS stoxscoop_dev.disclosure_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.disclosure_details_id_seq'::regclass),
    event_id integer NOT NULL,
    investor_category investor_category_enum NOT NULL,
    investor_name character varying(255) COLLATE pg_catalog."default",
    investor_country character varying(100) COLLATE pg_catalog."default",
    transaction_type transaction_type_enum NOT NULL,
    transaction_mode transaction_mode_enum,
    shares_transacted bigint,
    price_per_share numeric(18,4),
    transaction_value numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    stake_before numeric(8,4),
    stake_after numeric(8,4),
    stake_change numeric(8,4) GENERATED ALWAYS AS ((stake_after - stake_before)) STORED,
    transaction_date date,
    exchange character varying(10) COLLATE pg_catalog."default",
    description text COLLATE pg_catalog."default",
    CONSTRAINT disclosure_details_pkey PRIMARY KEY (id),
    CONSTRAINT disclosure_details_event_id_key UNIQUE (event_id)
)

CREATE TABLE IF NOT EXISTS stoxscoop_dev.financial_result_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.financial_result_details_id_seq'::regclass),
    event_id integer NOT NULL,
    period_quarter character varying(5) COLLATE pg_catalog."default",
    period_year integer,
    revenue numeric(18,2),
    revenue_yoy_pct numeric(8,2),
    ebitda numeric(18,2),
    ebitda_margin numeric(8,2),
    pat numeric(18,2),
    pat_yoy_pct numeric(8,2),
    eps numeric(10,4),
    beat_miss beat_miss_enum,
    guidance_revenue character varying(100) COLLATE pg_catalog."default",
    guidance_margin character varying(100) COLLATE pg_catalog."default",
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    key_highlight text COLLATE pg_catalog."default",
    description text COLLATE pg_catalog."default",
    CONSTRAINT financial_result_details_pkey PRIMARY KEY (id),
    CONSTRAINT financial_result_details_event_id_key UNIQUE (event_id)
)

CREATE TABLE IF NOT EXISTS stoxscoop_dev.fundraising_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.fundraising_details_id_seq'::regclass),
    event_id integer NOT NULL,
    issue_size numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    price_per_share numeric(18,4),
    number_of_shares bigint,
    allottee_name character varying(255) COLLATE pg_catalog."default",
    allottee_category character varying(50) COLLATE pg_catalog."default",
    coupon_rate numeric(6,2),
    maturity_date date,
    tenure_years numeric(5,1),
    purpose text COLLATE pg_catalog."default",
    open_date date,
    close_date date,
    subscription_times numeric(8,2),
    description text COLLATE pg_catalog."default",
    CONSTRAINT fundraising_details_pkey PRIMARY KEY (id),
    CONSTRAINT fundraising_details_event_id_key UNIQUE (event_id)
)

CREATE TABLE IF NOT EXISTS stoxscoop_dev.governance_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.governance_details_id_seq'::regclass),
    event_id integer NOT NULL,
    person_name character varying(255) COLLATE pg_catalog."default",
    designation character varying(100) COLLATE pg_catalog."default",
    change_type character varying(30) COLLATE pg_catalog."default",
    effective_date date,
    reason text COLLATE pg_catalog."default",
    regulator character varying(50) COLLATE pg_catalog."default",
    action_type character varying(100) COLLATE pg_catalog."default",
    penalty_amount numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    meeting_date date,
    agenda_summary text COLLATE pg_catalog."default",
    description text COLLATE pg_catalog."default",
    CONSTRAINT governance_details_pkey PRIMARY KEY (id),
    CONSTRAINT governance_details_event_id_key UNIQUE (event_id)
)

CREATE TABLE IF NOT EXISTS stoxscoop_dev.insider_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.insider_details_id_seq'::regclass),
    event_id integer NOT NULL,
    person_name character varying(255) COLLATE pg_catalog."default" NOT NULL,
    designation character varying(100) COLLATE pg_catalog."default",
    relationship character varying(100) COLLATE pg_catalog."default",
    transaction_type transaction_type_enum NOT NULL,
    shares_transacted bigint,
    price_per_share numeric(18,4),
    transaction_value numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    stake_before numeric(8,4),
    stake_after numeric(8,4),
    pledge_percentage numeric(8,4),
    sebi_disclosure_date date,
    transaction_date date,
    description text COLLATE pg_catalog."default",
    CONSTRAINT insider_details_pkey PRIMARY KEY (id),
    CONSTRAINT insider_details_event_id_key UNIQUE (event_id)
)

CREATE TABLE IF NOT EXISTS stoxscoop_dev.legal_details
(
    id integer NOT NULL DEFAULT nextval('stoxscoop.legal_details_id_seq'::regclass),
    event_id integer NOT NULL,
    forum character varying(100) COLLATE pg_catalog."default",
    case_number character varying(100) COLLATE pg_catalog."default",
    counterparty character varying(255) COLLATE pg_catalog."default",
    demand_amount numeric(18,2),
    penalty_amount numeric(18,2),
    currency character varying(3) COLLATE pg_catalog."default" DEFAULT 'INR'::character varying,
    company_stance character varying(20) COLLATE pg_catalog."default",
    outcome outcome_enum DEFAULT 'pending'::outcome_enum,
    order_date date,
    next_hearing_date date,
    contingent_liability boolean DEFAULT false,
    description text COLLATE pg_catalog."default",
    CONSTRAINT legal_details_pkey PRIMARY KEY (id),
    CONSTRAINT legal_details_event_id_key UNIQUE (event_id)
)

## Rules:

* Convert shares as numeric for example "18 lakh" → 1800000
* currency by default keep as INR unsel there is mention in the news like USD etc.
* capex_amount,total_size,rated_amount,transaction_value, revenue, ebita, pat,issue_size,penalty_amount,transaction_value,demand_amount,penalty_amount  should be in crores
* Return ONLY valid JSON
* Missing fields → null

---

# 🧠 Phase 4: Stock Resolution

## Source:

classification.ticker_symbol (is_active = true)

## Strategy:

1. Normalize names (lowercase, replace &, trim)
2. Exact match on name or Fuzzy match (pg_trgm similarity > 0.7)

## Output:

API: curl -X 'GET' \
  'http://localhost:8001/stocks/names' \
  -H 'accept: application/json'

  response:
  [
  {
    "id": 1,
    "names": [
      "ENVIRO INFRA ENGINEERS L"
    ]
  },
  {
    "id": 2,
    "names": [
      "KCK INDUSTRIES LTD"
    ]
  }]

---

# 🧱 Phase 5: Payload Mapping
API: 'POST' \
  'http://localhost:8001/api/v1dev/batches/with-events' \

Build payload:

{
"batch_name": "...",
"notes": "...",
"events": [
{
"stock_id": ...,
"batch_id": 0,
"event_type": "...",
"event_subtype": "...",
"event_date": "...",
"title": "...",
"summary": "...",
"signal_type": "...",
"signal_reason": "...",
"sentiment": "...",
"priority": "...",
"impact_score": ...,
"source_url": "...",
"source_name": "...",
"tags": [],
"detail": { ... extracted fields ... }
}
]
}

---

# 🔌 Phase 6: API Integration

POST payload to external API.

Requirements:

* Retry on failure (3 attempts)
* Handle HTTP 429 (rate limit)
* Log request + response

---

# ⚙️ LLM Integration

## Use Ollama API:

http://localhost:11434/api/generate

## Models:

* primary: local (llama3)
* fallback: cloud (deepseek/minimax)

## Guidelines:

* Always request JSON output
* Add validation layer before use

---

# 🧠 Rule-Based Optimization

Avoid LLM when possible:

* "bought shares" → disclosure:bulk_deal
* "appointed CFO" → governance:board_appointment
* "letter of intent" → business:order_win

---

# 🪵 Logging

* Structured logging
* Include:

  * request_id
  * stock_name
  * event_type
  * errors

---

# 🔐 Config

* Use `.env` for:

  * API URL
  * API keys

---

# 🧪 Validation

* Validate LLM output schema
* Validate stock_id exists
* Reject invalid events

---

# 🚀 Performance

* Batch processing
* Cache stock lookup in memory
* Avoid repeated DB queries

---

# 📦 Deliverables

1. Modular Python codebase
2. LLM integration layer
3. Stock resolver module
4. API client with retry
5. End-to-end pipeline
6. README with setup

---

# ⚠️ Critical Rules

* Do NOT generate SQL via LLM
* Do NOT trust LLM blindly
* Always validate before insert/API call
* Keep logic modular and extensible

---

Write clean, production-ready, scalable code.
