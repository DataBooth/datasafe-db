"""DataSafe DB - Secure data processing with DuckDB encryption and GDPR compliance."""

from .processor import (
    DataSafeDBProcessor,
    DataSafeDBProcessorError,
    ConfigurationError,
    DatabaseError,
)

__version__ = "0.1.0"
__all__ = [
    "DataSafeDBProcessor",
    "DataSafeDBProcessorError", 
    "ConfigurationError",
    "DatabaseError",
]

def main() -> None:
    print("Hello from datasafe-db!")
