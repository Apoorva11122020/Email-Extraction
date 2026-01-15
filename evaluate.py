"""
Evaluation script to measure extraction accuracy against ground truth.
Calculates per-field accuracy and overall accuracy metrics.
"""
import json
import logging
from typing import List, Dict, Any

logger = logging.getLogger("freight_extraction.evaluate")

EVALUATED_FIELDS = [
    'product_line',
    'origin_port_code',
    'origin_port_name',
    'destination_port_code',
    'destination_port_name',
    'incoterm',
    'cargo_weight_kg',
    'cargo_cbm',
    'is_dangerous'
]

# Rating thresholds
RATING_EXCEPTIONAL = 90
RATING_STRONG = 80
RATING_ACCEPTABLE = 70

# Display limits
MAX_ERRORS_DISPLAY = 5

def compare_field(field_name: str, predicted: Any, ground_truth: Any) -> bool:
    """Compare a single field value between predicted and ground truth."""
    if predicted is None and ground_truth is None:
        return True
    if predicted is None or ground_truth is None:
        return False
    
    try:
        if field_name in ['cargo_weight_kg', 'cargo_cbm']:
            return round(float(predicted), 2) == round(float(ground_truth), 2)
        elif field_name == 'is_dangerous':
            return bool(predicted) == bool(ground_truth)
        else:
            return str(predicted).strip().lower() == str(ground_truth).strip().lower()
    except (ValueError, TypeError):
        return False

def evaluate_extraction(predicted: List[Dict], ground_truth: List[Dict]) -> Dict[str, Any]:
    """Evaluate extraction accuracy against ground truth."""
    gt_by_id = {item['id']: item for item in ground_truth}
    
    field_correct = {field: 0 for field in EVALUATED_FIELDS}
    field_total = {field: 0 for field in EVALUATED_FIELDS}
    errors_by_field = {field: [] for field in EVALUATED_FIELDS}
    
    total_correct = 0
    total_fields = 0
    
    for pred in predicted:
        email_id = pred['id']
        
        if email_id not in gt_by_id:
            logger.warning(f"{email_id} not found in ground truth")
            continue
        
        gt = gt_by_id[email_id]
        
        for field in EVALUATED_FIELDS:
            pred_value = pred.get(field)
            gt_value = gt.get(field)
            
            is_correct = compare_field(field, pred_value, gt_value)
            
            if is_correct:
                field_correct[field] += 1
                total_correct += 1
            else:
                errors_by_field[field].append({
                    'email_id': email_id,
                    'predicted': pred_value,
                    'ground_truth': gt_value
                })
            
            field_total[field] += 1
            total_fields += 1
    
    field_accuracy = {
        field: (field_correct[field] / field_total[field]) * 100
        for field in EVALUATED_FIELDS
    }
    
    overall_accuracy = (total_correct / total_fields * 100) if total_fields > 0 else 0.0
    
    return {
        'overall_accuracy': overall_accuracy,
        'field_accuracy': field_accuracy,
        'field_correct': field_correct,
        'field_total': field_total,
        'total_correct': total_correct,
        'total_fields': total_fields,
        'errors_by_field': errors_by_field
    }


def get_rating(accuracy: float) -> str:
    """Get rating label based on accuracy score."""
    if accuracy >= RATING_EXCEPTIONAL:
        return "*** EXCEPTIONAL"
    elif accuracy >= RATING_STRONG:
        return "[+] STRONG"
    elif accuracy >= RATING_ACCEPTABLE:
        return "[o] ACCEPTABLE"
    return "[x] NEEDS IMPROVEMENT"


def get_field_indicator(accuracy: float) -> str:
    """Get visual indicator for field accuracy."""
    if accuracy == 100:
        return "[+]"
    elif accuracy >= RATING_EXCEPTIONAL:
        return "[o]"
    return "[x]"


def print_error_details(sorted_fields: List[tuple], errors_by_field: Dict[str, List]) -> None:
    """Print detailed error information for fields with errors."""
    print("\n" + "-" * 70)
    print("ERROR DETAILS (Fields with < 100% Accuracy)")
    print("-" * 70 + "\n")
    
    for field, accuracy in sorted_fields:
        if accuracy < 100 and errors_by_field[field]:
            errors = errors_by_field[field]
            print(f"\n{field} - {len(errors)} errors:")
            
            for error in errors[:MAX_ERRORS_DISPLAY]:
                print(f"  {error['email_id']}")
                print(f"    Predicted:     {error['predicted']}")
                print(f"    Ground Truth:  {error['ground_truth']}")
            
            if len(errors) > MAX_ERRORS_DISPLAY:
                print(f"  ... and {len(errors) - MAX_ERRORS_DISPLAY} more errors")


def print_evaluation_report(metrics: Dict[str, Any], show_errors: bool = False) -> None:
    """Print formatted evaluation report."""
    print("\n" + "=" * 70)
    print("EXTRACTION ACCURACY REPORT")
    print("=" * 70 + "\n")
    
    overall = metrics['overall_accuracy']
    print(f"OVERALL ACCURACY: {overall:.2f}%")
    print(f"  ({metrics['total_correct']}/{metrics['total_fields']} fields correct)\n")
    print(f"Rating: {get_rating(overall)}\n")
    
    print("-" * 70)
    print("PER-FIELD ACCURACY")
    print("-" * 70 + "\n")
    
    sorted_fields = sorted(metrics['field_accuracy'].items(), key=lambda x: x[1])
    
    for field, accuracy in sorted_fields:
        correct = metrics['field_correct'][field]
        total = metrics['field_total'][field]
        indicator = get_field_indicator(accuracy)
        print(f"{indicator} {field:25s}: {accuracy:6.2f}%  ({correct}/{total})")
    
    if show_errors:
        print_error_details(sorted_fields, metrics['errors_by_field'])
    
    print("\n" + "=" * 70 + "\n")


def main():
    """Main evaluation workflow."""
    from logger import setup_application_logging
    setup_application_logging(level=logging.INFO)
    
    print("\nStarting Evaluation...\n")
    
    try:
        with open('output.json', 'r') as f:
            predicted = json.load(f)
        with open('ground_truth.json', 'r') as f:
            ground_truth = json.load(f)
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("   Make sure you have:")
        print("   - output.json (run 'python extract.py' first)")
        print("   - ground_truth.json (provided with assessment)\n")
        return
    except Exception as e:
        logger.error(f"Error loading files: {e}", exc_info=True)
        return
    
    metrics = evaluate_extraction(predicted, ground_truth)
    print_evaluation_report(metrics, show_errors=True)
    
    try:
        with open('evaluation_metrics.json', 'w', encoding='utf-8') as f:
            save_metrics = {k: v for k, v in metrics.items() if k != 'errors_by_field'}
            json.dump(save_metrics, f, indent=2)
        print("Metrics saved to evaluation_metrics.json\n")
    except Exception as e:
        logger.error(f"Failed to save metrics file: {e}", exc_info=True)


if __name__ == "__main__":
    main()
