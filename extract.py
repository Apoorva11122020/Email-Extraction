"""
Main extraction script for processing freight forwarding emails using Groq LLM.
Implements retry logic, error handling, and structured output validation.
"""
import os
import time
import json
import logging
from typing import List, Dict, Optional
from groq import Groq
from dotenv import load_dotenv
from schemas import ShipmentExtraction
from prompts import CURRENT_PROMPT

logger = logging.getLogger("freight_extraction.extract")
load_dotenv()

# API Configuration
api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    raise ValueError(
        "GROQ_API_KEY not found. Set it in .env file or as environment variable. "
        "Get your API key from: https://console.groq.com"
    )

client = Groq(api_key=api_key)

# Model and retry configuration
MODEL_NAME = "llama-3.3-70b-versatile"
TEMPERATURE = 0
MAX_RETRIES = 3
INITIAL_RETRY_DELAY = 2
REQUEST_DELAY = 2

def format_port_codes_reference(port_codes: List[Dict]) -> str:
    """Format port codes reference for inclusion in prompt."""
    lines = [f"{port['code']}: {port['name']}" for port in port_codes]
    return "\n".join(lines)

def create_extraction_prompt(email: Dict, port_codes_reference: str) -> str:
    """Create extraction prompt for a single email."""
    return CURRENT_PROMPT.format(
        subject=email.get('subject', ''),
        body=email.get('body', ''),
        port_codes=port_codes_reference
    )

def call_llm_with_retry(prompt: str, max_retries: int = MAX_RETRIES) -> Optional[str]:
    """Call Groq LLM with exponential backoff retry logic."""
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=TEMPERATURE
            )
            return response.choices[0].message.content
        
        except Exception as e:
            wait_time = INITIAL_RETRY_DELAY * (2 ** attempt)
            
            if attempt < max_retries - 1:
                logger.warning(f"API call failed (attempt {attempt + 1}/{max_retries}), retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                logger.error(f"API call failed after {max_retries} attempts: {e}")
                return None

def strip_markdown_fences(text: str) -> str:
    """Remove markdown code fences from text."""
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


def parse_llm_response(response_text: str, email_id: str) -> Optional[Dict]:
    """Parse LLM response and extract JSON."""
    if not response_text:
        logger.warning(f"Empty response for {email_id}")
        return None
    
    try:
        text = strip_markdown_fences(response_text)
        return json.loads(text)
    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing failed for {email_id}: {e}")
        return None

def create_null_extraction(email_id: str) -> ShipmentExtraction:
    """Create extraction with all null values for failed extractions."""
    return ShipmentExtraction(
        id=email_id,
        product_line=None,
        origin_port_code=None,
        origin_port_name=None,
        destination_port_code=None,
        destination_port_name=None,
        incoterm=None,
        cargo_weight_kg=None,
        cargo_cbm=None,
        is_dangerous=False
    )

def match_port_info(port_code: Optional[str], port_codes: List[Dict]) -> tuple[Optional[str], Optional[str]]:
    """Match port code and return canonical (code, name) pair."""
    if not port_code:
        return None, None
    
    port_code = port_code.upper().strip()
    names = [port['name'] for port in port_codes if port['code'] == port_code]
    
    if not names:
        return None, None
    
    return port_code, min(names, key=len)

def extract_email(email: Dict, port_codes: List[Dict], port_codes_reference: str) -> ShipmentExtraction:
    """Extract shipment details from a single email."""
    email_id = email['id']
    logger.info(f"Processing {email_id}")
    
    prompt = create_extraction_prompt(email, port_codes_reference)
    response_text = call_llm_with_retry(prompt)
    extracted_data = parse_llm_response(response_text, email_id)
    
    if not extracted_data:
        logger.warning(f"Extraction failed for {email_id}, using null values")
        return create_null_extraction(email_id)
    
    # Validate port codes and get canonical names
    origin_code, canonical_origin_name = match_port_info(extracted_data.get('origin_port_code'), port_codes)
    dest_code, canonical_dest_name = match_port_info(extracted_data.get('destination_port_code'), port_codes)
    
    # Prefer LLM-provided port names (may include ICD suffix or multiple ports), fallback to canonical
    origin_name = extracted_data.get('origin_port_name') or canonical_origin_name
    dest_name = extracted_data.get('destination_port_name') or canonical_dest_name
    
    try:
        extraction = ShipmentExtraction(
            id=email_id,
            product_line=extracted_data.get('product_line'),
            origin_port_code=origin_code,
            origin_port_name=origin_name,
            destination_port_code=dest_code,
            destination_port_name=dest_name,
            incoterm=extracted_data.get('incoterm'),
            cargo_weight_kg=extracted_data.get('cargo_weight_kg'),
            cargo_cbm=extracted_data.get('cargo_cbm'),
            is_dangerous=extracted_data.get('is_dangerous', False)
        )
        logger.info(f"Successfully extracted {email_id}")
        return extraction
    except Exception as e:
        logger.error(f"Validation failed for {email_id}: {e}", exc_info=True)
        return create_null_extraction(email_id)

def log_summary(emails_count: int, failed_count: int, elapsed_time: float) -> None:
    """Log extraction summary statistics."""
    logger.info("=" * 60)
    logger.info(f"Extraction completed in {elapsed_time:.1f} seconds")
    logger.info(f"Processed: {emails_count} emails")
    logger.info(f"Successful: {emails_count - failed_count}")
    logger.info(f"Failed: {failed_count}")


def main():
    """Main extraction workflow."""
    from logger import setup_application_logging
    log_file = setup_application_logging(level=logging.INFO)
    
    logger.info("=" * 60)
    logger.info("FREIGHT FORWARDING EMAIL EXTRACTION")
    logger.info("=" * 60)
    logger.info(f"Logs will be saved to: {log_file}")
    
    try:
        with open('emails_input.json', 'r') as f:
            emails = json.load(f)
        with open('port_codes_reference.json', 'r') as f:
            port_codes = json.load(f)
        port_codes_reference = format_port_codes_reference(port_codes)
        logger.info(f"Loaded {len(emails)} emails and {len(port_codes)} port code entries")
    except Exception as e:
        logger.error(f"Failed to load input files: {e}", exc_info=True)
        raise
    
    logger.info("Starting extraction (this may take 5-10 minutes)...")
    
    results = []
    start_time = time.time()
    failed_count = 0
    
    for i, email in enumerate(emails, 1):
        try:
            logger.info(f"Processing email {i}/{len(emails)}")
            extraction = extract_email(email, port_codes, port_codes_reference)
            results.append(extraction.model_dump(mode='json', exclude_none=False))
            
            if i < len(emails):
                time.sleep(REQUEST_DELAY)
        except Exception as e:
            failed_count += 1
            logger.error(f"Critical error processing email {i}: {e}", exc_info=True)
    
    log_summary(len(emails), failed_count, time.time() - start_time)
    
    try:
        with open('output.json', 'w') as f:
            json.dump(results, f, indent=2)
        logger.info("Results saved to output.json")
        logger.info("Run 'python evaluate.py' to measure accuracy.")
    except Exception as e:
        logger.error(f"Failed to save output file: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
