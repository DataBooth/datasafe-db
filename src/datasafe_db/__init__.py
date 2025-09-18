"""DataSafe DB - Secure data processing with DuckDB encryption and GDPR compliance."""

from .processor import (
    DataSafeDBProcessor,
    DataSafeDBProcessorError,
    ConfigurationError,
    DatabaseError,
)
from .config import DataSafeConfig, load_config
from .security import SecurityError, SQLSecurityValidator, create_security_validator

__version__ = "0.1.0"
__all__ = [
    "DataSafeDBProcessor",
    "DataSafeDBProcessorError", 
    "ConfigurationError",
    "DatabaseError",
    "DataSafeConfig",
    "load_config",
    "SecurityError",
    "SQLSecurityValidator",
    "create_security_validator",
]

def main() -> None:
    print("Hello from datasafe-db!")
