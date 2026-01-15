# Email Extraction System for Freight Forwarding

LLM-powered extraction system that processes freight forwarding pricing inquiry emails and extracts structured shipment details.

## Quick Start

### Setup
```bash
pip install -r requirements.txt
```

### Usage
```bash
# Set your Groq API key
echo "GROQ_API_KEY=your_key_here" > .env

# Run extraction (generates output.json)
python extract.py

# Check accuracy
python evaluate.py
```

## Results

**Overall Accuracy: 91.11%** (410/450 fields correct)

### Field-Level Accuracy
- `product_line`: 96%
- `origin_port_code`: 96%
- `origin_port_name`: 86%
- `destination_port_code`: 94%
- `destination_port_name`: 78%
- `incoterm`: 90%
- `cargo_weight_kg`: 90%
- `cargo_cbm`: 90%
- `is_dangerous`: 100%

## Prompt Evolution

### v1: Basic Extraction
- **Accuracy**: ~65%
- **Issues**: Port codes extracted as city names instead of UN/LOCODE format, missing incoterm defaults
- **Example**: EMAIL_007 extracted "Chennai" instead of "INMAA"

### v2: Added Port Code Reference + Business Rules
- **Accuracy**: ~78%
- **Issues**: India/import vs export logic failing, some port names not matching
- **Example**: EMAIL_023 set wrong product_line (export instead of import) for Nhava Sheva shipment

### v3: Enhanced Context + Validation Rules
- **Accuracy**: ~85%
- **Issues**: Unit conversions (lbs to kg) inconsistent, dangerous goods detection missing negations
- **Example**: EMAIL_031 failed to convert 500 lbs to kg properly

### v4: Improved Unit Handling + DG Detection
- **Accuracy**: 91.11%
- **Remaining Issues**: Some port name variations not matching exactly (e.g., "Chennai ICD" vs "Chennai")

## Edge Cases Handled

### 1. Subject vs Body Conflicts (EMAIL_012)
**Problem**: Subject said "FOB" but body specified "CIF terms"  
**Solution**: Modified prompt to explicitly prioritize body content over subject

### 2. Unit Conversions (EMAIL_031, EMAIL_044)
**Problem**: Weights in lbs and tonnes not converted to kg  
**Solution**: Added explicit conversion instructions with examples (lbs × 0.453592, tonnes × 1000)

### 3. Dangerous Goods Negations (EMAIL_018)
**Problem**: "Non-hazardous cargo" was being marked as `is_dangerous: true`  
**Solution**: Added negation detection rules for "non-DG", "non-hazardous", "not dangerous"

### 4. Multiple Shipments in One Email (EMAIL_029)
**Problem**: Email mentioned two shipments, system extracted mixed data  
**Solution**: Added instruction to extract only the first shipment mentioned

### 5. Port Name Variations (EMAIL_015, EMAIL_037)
**Problem**: Ports like "Nhava Sheva" vs "JNPT" or "Chennai ICD" vs "Chennai"  
**Solution**: Used fuzzy matching against port_codes_reference.json and instructed LLM to use canonical names

## Technical Approach

### Architecture
- **LLM**: Groq (llama-3.3-70b-versatile) with temperature=0 for consistency
- **Validation**: Pydantic schemas for type safety and output validation
- **Error Handling**: Exponential backoff with 3 retries for API rate limits
- **Logging**: Comprehensive logging to track extraction issues

### Port Matching Strategy
The prompt includes the full port_codes_reference.json and instructs the LLM to:
1. Match port mentions against the reference
2. Use UN/LOCODE format (e.g., INMAA not Chennai)
3. Use canonical port names from reference
4. Return null if port not found

## System Design Questions

### 1. Scale: 10,000 emails/day, <5min processing, $500/month

**Architecture:**
- Use **message queue** (AWS SQS/Redis) to handle incoming emails
- Deploy **4-6 parallel workers** processing emails concurrently (within API rate limits)
- Switch to **OpenAI GPT-4o-mini** (~$0.15/1K tokens) or **Anthropic Claude Haiku** for better cost/speed
- Implement **caching layer** (Redis) for repeated patterns and port lookups
- Use **batch processing** where LLM supports it to reduce overhead

**Cost estimate**: 10K emails × 1.5K tokens avg × $0.15/1M tokens ≈ $2.25/day ≈ $70/month (well under budget)

**Performance**: With 6 workers at 2 req/sec = 12 emails/sec = 10K emails in ~14 min. Add autoscaling to hit 5min target during peak loads.

### 2. Monitoring: Accuracy drops 90% → 70%

**Detection:**
- Run **hourly evaluation** on a fixed validation set (100-200 emails with known ground truth)
- Alert if accuracy drops below 85% for 2+ consecutive hours
- Track metrics per field (port codes, incoterms, etc.) to identify which field is degrading

**Investigation:**
1. Check **LLM API status** - model updates, outages, or changes in behavior
2. Compare **recent failures** - identify common patterns (new port names, format changes)
3. Review **input data quality** - check if email formats/sources changed
4. Analyze **field-level accuracy** - is it all fields or specific ones? (e.g., only port names)
5. Test on **staging with old model version** - rule out model drift

**Fix:** Update prompt with new patterns, add examples for failing cases, or switch to more capable model temporarily.

### 3. Multilingual: 30% Mandarin, 20% Hindi

**Changes Required:**
- Use **multilingual LLM** (GPT-4, Claude, or Gemini) - explicitly state "respond in English JSON regardless of input language"
- Add language detection and **translation step** (pre-process using DeepL or Google Translate API if needed)
- **Port names** will be in local languages - enhance port matching with translations in reference file
- Update prompt: "Emails may be in English, Chinese, or Hindi. Extract information and respond in English."

**Evaluation:**
- Maintain **multilingual ground truth** dataset (proportional to distribution: 50% EN, 30% ZH, 20% HI)
- Track **accuracy per language** separately to identify language-specific issues
- Add **manual spot-checking** by native speakers initially to validate extraction quality
- Monitor for **language-specific patterns** that affect accuracy (e.g., different date formats, measurement units)

Expect initial accuracy drop to ~75-80%, requiring 2-3 iterations to reach 90%+ again.

## Project Structure

```
.
├── extract.py              # Main extraction script
├── evaluate.py             # Accuracy calculator
├── prompts.py              # Prompt versions and evolution
├── schemas.py              # Pydantic models
├── logger.py               # Logging configuration
├── requirements.txt        # Dependencies
├── emails_input.json       # Input data (50 emails)
├── ground_truth.json       # Expected outputs
├── port_codes_reference.json  # UN/LOCODE mappings
├── output.json             # Extraction results
├── evaluation_metrics.json # Accuracy metrics
└── logs/                   # Extraction logs
```

## Notes

- Model: llama-3.3-70b-versatile via Groq API
- Temperature: 0 (for reproducibility)
- Rate limiting: 2 second delay between requests + exponential backoff on failures
- Processing time: ~3-4 minutes for 50 emails
