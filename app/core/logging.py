"""
Logging configuration for production and development.

- Development: Console logging with colors and rich tracebacks.
- Production: JSON logging for aggregation/parsing.
"""
import logging
import sys
import json
from datetime import datetime
from app.config import get_settings

class JSONFormatter(logging.Formatter):
    """JSON formatter for production logging."""
    
    def format(self, record):
        log_obj = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
        }
        
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
            
        return json.dumps(log_obj)

def convert_level(level_str: str) -> int:
    """Convert string level to logging constant."""
    return getattr(logging, level_str.upper(), logging.INFO)

def configure_logging():
    """Configure logging based on environment."""
    settings = get_settings()
    level = convert_level("DEBUG" if settings.env == "development" else "INFO")
    
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # clear existing handlers
    root_logger.handlers = []
    
    handler = logging.StreamHandler(sys.stdout)
    
    if settings.is_production:
        # Production: JSON, No colors, Info+
        handler.setFormatter(JSONFormatter())
    else:
        # Development: Standard format, Debug+
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        )
        handler.setFormatter(formatter)
        
    root_logger.addHandler(handler)
    
    # Silence noisy libraries in production
    if settings.is_production:
        logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
        logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
