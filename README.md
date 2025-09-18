# DataSafe DB

A Python package for secure data processing with DuckDB's native encryption and GDPR compliance features.

## Overview

**DataSafe DB** leverages [DuckDB](https://duckdb.org/)'s native AES-256-GCM encryption (introduced in version 1.4.0) to securely handle sensitive data. It provides a lightweight, privacy-focused framework for extracting, transforming, and loading (ETL) data into an encrypted DuckDB database, with dynamic data masking and robust logging for compliance with regulations like GDPR and CCPA.

## Features

- **🔐 Encryption**: Uses DuckDB's AES-256-GCM encryption to secure database files
- **🎭 Data Masking**: Applies dynamic masking rules (e.g., initial-only names, rounded ages)
- **🌐 Secure Data Loading**: Extracts data from HTTPS URLs using DuckDB's `httpfs` extension
- **📋 GDPR Compliance**: Supports data subject rights (access, update, delete)
- **📝 Audit Logging**: Choose between `loguru` (simple) or `logfire` (structured) logging
- **⚙️ Configurable**: External SQL files for masking rules and flexible configurations

## Quick Start

### Installation

```bash
uv add datasafe-db
```

### Basic Usage

```python
from datasafe_db import DataSafeDBProcessor

# Initialize with encryption
processor = DataSafeDBProcessor(
    db_path='secure_data.duckdb',
    env_key_name='DUCKDB_KEY',
    use_https=True,
    logger_type='loguru'
)

# Process Titanic dataset
titanic_url = 'https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv'
processor.extract(titanic_url, columns=['PassengerId', 'Name', 'Age', 'Sex', 'Survived'])
processor.transform()
processor.load()

# Query results
results = processor.query("SELECT * FROM users LIMIT 5")
print("Sample masked users:", results)

processor.close()
```

## Development

This project uses [uv](https://github.com/astral-sh/uv) for dependency management.

```bash
# Clone the repository
git clone https://github.com/databooth/datasafe-db.git
cd datasafe-db

# Install dependencies
uv sync

# Run tests
uv run pytest

# Format and lint
uv run ruff format
uv run ruff check
```

## License

MIT License - see [LICENSE](LICENSE) for details.

## Contributing

Contributions are welcome! Please see our contributing guidelines and open an issue or pull request.