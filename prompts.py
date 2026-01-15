"""
Prompt evolution for LLM-based email extraction.
Shows iteration from v1 to v3 with improvements.
"""

# Version 1: Basic extraction prompt
PROMPT_V1 = """You are extracting shipment details from freight forwarding emails.

Extract the following information from the email:
- Product line (import or export LCL)
- Origin and destination ports (with UN/LOCODE codes)
- Incoterm (FOB, CIF, etc.)
- Cargo weight in kg
- Cargo volume in CBM
- Whether cargo is dangerous goods

Email:
Subject: {subject}
Body: {body}

Port codes reference:
{port_codes}

Return ONLY a JSON object with these fields:
{{
  "product_line": "pl_sea_import_lcl or pl_sea_export_lcl",
  "origin_port_code": "5-letter code",
  "origin_port_name": "port name",
  "destination_port_code": "5-letter code",
  "destination_port_name": "port name",
  "incoterm": "FOB/CIF/etc",
  "cargo_weight_kg": 0.0,
  "cargo_cbm": 0.0,
  "is_dangerous": false
}}
"""

# Version 2: Added explicit business rules and examples
PROMPT_V2 = """You are extracting shipment details from freight forwarding pricing enquiry emails.

BUSINESS RULES:
1. Product Line Detection:
   - If DESTINATION is India → "pl_sea_import_lcl"
   - If ORIGIN is India → "pl_sea_export_lcl"
   - Indian ports have codes starting with "IN" (e.g., INMAA, INNSA, INBLR)

2. Port Codes:
   - Use UN/LOCODE format (5 letters: 2-letter country + 3-letter location)
   - Always use the canonical port name from the reference for the matched code
   - If port not found in reference → use null

3. Incoterms:
   - Valid: FOB, CIF, CFR, EXW, DDP, DAP, FCA, CPT, CIP, DPU
   - If not mentioned or ambiguous → default to "FOB"
   - Normalize to uppercase

4. Numeric Values:
   - Round weight and CBM to 2 decimal places
   - Convert: lbs × 0.453592 = kg, tonnes × 1000 = kg
   - "TBD", "N/A", "to be confirmed" → null
   - Missing values → null (not 0)

5. Dangerous Goods:
   - Keywords: "DG", "dangerous", "hazardous", "Class X", "IMO", "IMDG" → true
   - Negations: "non-hazardous", "non-DG", "not dangerous", "non hazardous" → false
   - No mention → false

6. Conflict Resolution:
   - Body takes precedence over subject
   - Extract only the FIRST shipment if multiple mentioned
   - Use direct origin→destination, not transshipment ports

Email to extract:
Subject: {subject}
Body: {body}

Available Port Codes:
{port_codes}

Return ONLY valid JSON (no markdown, no explanations):
{{
  "product_line": "pl_sea_import_lcl or pl_sea_export_lcl or null",
  "origin_port_code": "5-letter UN/LOCODE or null",
  "origin_port_name": "canonical name from reference or null",
  "destination_port_code": "5-letter UN/LOCODE or null",
  "destination_port_name": "canonical name from reference or null",
  "incoterm": "FOB/CIF/etc or null",
  "cargo_weight_kg": 0.0 or null,
  "cargo_cbm": 0.0 or null,
  "is_dangerous": true or false
}}
"""

# Version 3: Ultra-optimized for maximum accuracy
PROMPT_V3 = """You are a freight forwarding data extraction specialist. Extract shipment details from pricing enquiry emails with high accuracy.

=== CRITICAL BUSINESS RULES ===

1. PRODUCT LINE (MANDATORY):
   - Check if DESTINATION port code starts with "IN" → "pl_sea_import_lcl"
   - Check if ORIGIN port code starts with "IN" → "pl_sea_export_lcl"
   - If NEITHER origin nor destination is India → null
   - Example: Shanghai (CNSHA) → Chennai (INMAA) = IMPORT (destination is India)
   - Example: Chennai (INMAA) → Busan (KRPUS) = EXPORT (origin is India)
   - Example: Shanghai (CNSHA) → Hamburg (DEHAM) = null (no India involved)

2. PORT MATCHING STRATEGY:
   - Match port names (case-insensitive) from email to the port codes reference
   - Common abbreviations: HK/Hong Kong→HKHKG, Mumbai/Bombay→INNSA, Chennai/Madras→INMAA
   - Port name variations: "ICD Bangalore", "Chennai ICD", "Nhava Sheva" are valid
   - ALWAYS use the canonical "name" field from the reference for matched code
   - If port cannot be identified → set both code and name to null

3. INCOTERM HANDLING:
   - Valid incoterms: FOB, CIF, CFR, EXW, DDP, DAP, FCA, CPT, CIP, DPU
   - Extract if explicitly mentioned in email (subject or body)
   - If ambiguous (e.g., "FOB or CIF") → use the first one mentioned ("FOB")
   - If not mentioned at all → default to "FOB" (standard assumption in freight forwarding)
   - Body overrides subject if they conflict
   - Normalize to UPPERCASE

4. NUMERIC EXTRACTION:
   - Weight conversions: lbs × 0.453592 → kg, tonnes/MT × 1000 → kg
   - Always round to 2 decimal places
   - "TBD", "N/A", "to be confirmed", "pending" → null
   - Explicit zero ("0 kg", "0 CBM") → 0.0
   - Missing values → null (not 0)
   - Ranges ("100-150 kg") → use the LOWER bound (100.0)
   - Multiple values → use the FIRST value mentioned
   - Do NOT calculate CBM from dimensions (L×W×H/1000000) → set to null

5. DANGEROUS GOODS DETECTION:
   - TRUE if contains: "DG", "dangerous", "hazardous", "Class 3", "Class 9", "IMO", "IMDG", "UN number", "hazmat", "flammable"
   - FALSE if contains: "non-hazardous", "non-DG", "not dangerous", "non hazardous", "non DG", "general cargo", "regular cargo"
   - Negations override positive keywords (e.g., "non-hazardous" beats "hazardous")
   - Default if not mentioned: false
   - If explicitly stated as "general cargo" or "regular shipment": false

6. CONFLICT RESOLUTION:
   - Email body takes precedence over subject line
   - If multiple shipments mentioned, extract ONLY the first one
   - Ignore intermediate/transshipment ports, use direct origin→destination

=== EMAIL TO PROCESS ===

Subject: {subject}
Body: {body}

=== PORT CODES REFERENCE ===
{port_codes}

=== OUTPUT INSTRUCTIONS ===
Return ONLY a valid JSON object (no markdown code blocks, no explanations).
All string fields must use double quotes.
Use null (not "null", not 0, not "") for missing values.

OUTPUT FORMAT (extract actual values from the email above):
{{
  "product_line": "pl_sea_import_lcl",
  "origin_port_code": "CNSHA",
  "origin_port_name": "Shanghai",
  "destination_port_code": "INMAA",
  "destination_port_name": "Chennai (Madras)",
  "incoterm": "CIF",
  "cargo_weight_kg": 1250.50,
  "cargo_cbm": 15.75,
  "is_dangerous": false
}}

Note: All fields can be null if not found. Only extract what is explicitly stated in the email.
"""

# Current active prompt (use this in extract.py)
CURRENT_PROMPT = PROMPT_V3
