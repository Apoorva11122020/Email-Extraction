"""
Simplified logging configuration for the freight forwarding extraction system.
"""
import logging
from datetime import datetime
from pathlib import Path

def setup_application_logging(level: int = logging.INFO) -> Path:
    """
    Set up simple logging with console and file output.
    
    Args:
        level: Logging level (INFO, DEBUG, etc.)
        
    Returns:
        Path to log file
    """
    # Create logs directory
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # Generate timestamped log file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = logs_dir / f"extraction_{timestamp}.log"
    
    # Simple format: timestamp | level | message
    log_format = '%(asctime)s | %(levelname)-8s | %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # Configure logging to both file and console
    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    return log_file
