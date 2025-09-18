Below is a README file for the `DataSafeDBProcessor` project, describing its purpose, functionality, and usage, with a focus on leveraging DuckDB’s new encryption feature introduced in version 1.4.0. The README is written in a clear, professional format suitable for a GitHub repository or project documentation. It covers the **what** (purpose and features), **why** (motivation and benefits), and **how** (setup and usage), tailored to the class’s capabilities, including encryption, data masking, HTTPS data loading, and logging options.

---

# DataSafeDBProcessor

## Overview

**DataSafeDBProcessor** is a Python-based data processing class that leverages [DuckDB](https://duckdb.org/)’s native AES-256-GCM encryption (introduced in version 1.4.0, released September 16, 2025) to securely handle sensitive data. It provides a lightweight, privacy-focused framework for extracting, transforming, and loading (ETL) data into an encrypted DuckDB database, with dynamic data masking and robust logging for compliance with regulations like GDPR and CCPA.

The project processes datasets (e.g., the Titanic CSV over HTTPS) while ensuring data privacy through encryption at rest, masking of sensitive fields (e.g., names, ages), and audit logging. It supports flexible configurations, including external SQL files for masking rules and a choice between `loguru` or `logfire` for logging.

## Why Use DataSafeDBProcessor?

- **Secure Data Handling**: Utilizes DuckDB’s new native encryption to protect data at rest, ensuring compliance with GDPR (Article 32), HIPAA, and similar regulations.
- **Privacy by Design**: Implements data minimization via dynamic masking rules stored in the database (e.g., pseudonymizing names, rounding ages), reducing the risk of exposing personal data.
- **Compliance Support**: Includes methods for GDPR user rights (access, rectification, erasure) and audit logging for accountability (Article 30).
- **Flexibility**: Supports HTTPS data sources (CSV/Parquet), external SQL files for configuration, and two logging libraries (`loguru`, `logfire`) for different observability needs.
- **Lightweight and Modern**: Built with `pathlib` for cross-platform file handling and DuckDB for fast, embeddable analytics without server setup.

This project is ideal for developers building secure, compliance-ready data pipelines for sensitive datasets, such as in healthcare, finance, or user analytics.

## Features

- **Encryption**: Uses DuckDB’s AES-256-GCM encryption to secure database files, with keys managed via environment variables.
- **Data Masking**: Applies dynamic masking rules (e.g., initial-only names, rounded ages) stored in a database table, loaded from `.sql` files.
- **HTTPS Data Loading**: Extracts data from secure URLs (e.g., Titanic dataset CSV) using DuckDB’s `httpfs` extension.
- **GDPR Compliance**: Supports data subject rights (access, update, delete) and data minimization (purge old data).
- **Logging Options**: Choose between `loguru` (simple, file-based with rotation) or `logfire` (structured logging for observability).
- **Error Handling**: Robust validation for paths, URLs, and encryption keys, with detailed audit logs.

## Prerequisites

- **Python**: 3.8+
- **Dependencies**:
  - `duckdb>=1.4.0` (for native encryption)
  - `python-dotenv` (for secure key management)
  - `loguru` (for simple logging)
  - `logfire` (for structured logging; optional)
- **Files**:
  - `.env` with `DUCKDB_KEY=your_secure_key_here`
  - `create_masking_rules.sql` and `insert_default_rules.sql` (provided below)

## Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd DataSafeDBProcessor
   ```

2. Install dependencies:
   ```bash
   pip install duckdb python-dotenv loguru logfire
   ```

3. Create a `.env` file in the project root:
   ```env
   DUCKDB_KEY=your_secure_key_here
   ```
   Ensure `.env` is excluded from version control (add to `.gitignore`).

4. Create SQL files for masking rules:

   **create_masking_rules.sql**:
   ```sql
   CREATE TABLE IF NOT EXISTS masking_rules (
       column_name VARCHAR,
       masking_type VARCHAR,  -- e.g., INITIAL, HASH, ROUND
       param INTEGER  -- Optional parameter, e.g., rounding interval
   )
   ```

   **insert_default_rules.sql**:
   ```sql
   INSERT INTO masking_rules
   SELECT * FROM (VALUES
       ('Name', 'INITIAL', NULL),
       ('Age', 'ROUND', 5)
   ) AS t(column_name, masking_type, param)
   WHERE NOT EXISTS (SELECT 1 FROM masking_rules)
   ```

5. Secure file permissions:
   ```bash
   chmod 600 .env *.sql secure_data.duckdb duckdb_audit.log
   ```

## Usage

The `DataSafeDBProcessor` class processes data from a secure HTTPS source (e.g., Titanic CSV), applies masking, and stores it in an encrypted DuckDB database. Here’s an example:

```python
from DataSafeDBProcessor import DataSafeDBProcessor

try:
    # Initialize with loguru (or use logger_type="logfire")
    processor = DataSafeDBProcessor(
        db_path='secure_data.duckdb',
        env_key_name='DUCKDB_KEY',
        use_https=True,
        logger_type='loguru'
    )

    # Extract from Titanic dataset
    titanic_url = 'https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv'
    processor.extract(titanic_url, columns=['PassengerId', 'Name', 'Age', 'Sex', 'Survived'])

    # Transform (apply masking rules and filter age > 21)
    processor.transform()

    # Load into encrypted database
    processor.load()

    # Query results
    results = processor.query("SELECT * FROM users LIMIT 5")
    print("Sample masked and filtered users (age > 21):", results)

    # GDPR compliance: user rights
    print("User 1 data:", processor.get_user(1))
    processor.update_user(1, "A***", 30)  # Update masked fields
    processor.delete_user(3)  # Delete user
    processor.purge_old_data(30)  # No-op for Titanic dataset

    # View masking rules
    rules = processor.query("SELECT * FROM masking_rules")
    print("Masking rules:", rules)

    # Close connection
    processor.close()

except Exception as e:
    print(f"Error: {e}")
    if processor.logger:
        processor.logger.error(f"Script error: {e}")
```

### Output
- **Database**: `secure_data.duckdb` (encrypted) contains masked data (e.g., `Name` as "S***", `Age` rounded to nearest 5).
- **Logs**: `duckdb_audit.log` records all actions (connections, queries, masking).
- **Console**: Shows sample results, e.g., `[(1, 'A***', 30, 'male', 0), ...]`.

### Switching Loggers
- Use `logger_type="loguru"` for human-readable logs with file rotation.
- Use `logger_type="logfire"` for structured JSON logs, ideal for observability tools.
- Logs are written to `duckdb_audit.log` in both cases.

### For Parquet Data
To use a Parquet file (e.g., `https://www.timestored.com/data/sample/titanic.parquet`), modify `reader_func` in the `extract` method:
```python
reader_func = "read_parquet"
```

## How It Works

1. **Encryption**: Leverages DuckDB 1.4.0’s native AES-256-GCM encryption to secure the database file. The key is loaded from `.env` via `python-dotenv`.
2. **Data Extraction**: Fetches data from HTTPS URLs (CSV/Parquet) using `httpfs`, ensuring secure transfer (GDPR Article 32).
3. **Transformation**: Applies dynamic masking rules from the `masking_rules` table (e.g., `INITIAL` for names, `ROUND` for ages), loaded from `.sql` files.
4. **Loading**: Stores masked data in an encrypted `users` table.
5. **Compliance**: Supports GDPR rights (access, rectification, erasure) and logs all actions for auditability.
6. **Logging**: Configurable with `loguru` (simple, file-based) or `logfire` (structured, observability-focused).

## Customization

- **Add Masking Rules**: Edit `insert_default_rules.sql` or insert new rules:
  ```sql
  INSERT INTO masking_rules VALUES ('Sex', 'HASH', NULL);
  ```
- **Extend SQL Files**: Add more `.sql` files for other queries (e.g., `load.sql`) and call `_execute_sql_from_file`.
- **Logfire Advanced Features**: Configure `logfire` with an API key for cloud-based observability (see [Logfire docs](https://logfire.ai/docs)).

## Contributing

Contributions are welcome! Please:
1. Fork the repository.
2. Create a feature branch (`git checkout -b feature/YourFeature`).
3. Commit changes (`git commit -m 'Add YourFeature'`).
4. Push to the branch (`git push origin feature/YourFeature`).
5. Open a pull request.

## License

MIT License. See `LICENSE` for details.

## Acknowledgments

- DuckDB team for native encryption in version 1.4.0.
- Titanic dataset from [DataScienceDojo](https://github.com/datasciencedojo/datasets).
- `loguru` and `logfire` for robust logging solutions.

---

This README provides a comprehensive guide to the project, emphasizing DuckDB’s encryption feature and the class’s privacy and compliance capabilities. If you need adjustments (e.g., adding a specific section, changing tone, or including a license file), let me know!


---

Draft version of DataSafeDBProcessor class:
```python
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
import duckdb
import os

# Import logging libraries (only one will be used based on user choice)
try:
    from loguru import logger as loguru_logger
except ImportError:
    loguru_logger = None
try:
    import logfire as logfire_logger
except ImportError:
    logfire_logger = None

class DataSafeDBProcessor:
    def __init__(self, db_path: str, env_key_name: Optional[str] = None, use_https: bool = False, logger_type: str = "loguru"):
        self.db_path = Path(db_path).resolve()
        if not self.db_path.parent.exists():
            raise ValueError(f"Database parent directory does not exist: {self.db_path.parent}")
        self.env_key_name = env_key_name
        self.encryption_key = self._load_encryption_key()
        self.use_https = use_https
        self.logger_type = logger_type.lower()
        self.logger = self._setup_logger()
        self.con = None
        self._connect()

    def _setup_logger(self):
        """Configure the chosen logger (loguru or logfire)."""
        log_file = "duckdb_audit.log"
        if self.logger_type == "loguru":
            if not loguru_logger:
                raise ImportError("loguru is not installed. Run 'pip install loguru' or use logfire.")
            loguru_logger.remove()  # Clear default handlers
            loguru_logger.add(log_file, rotation="10 MB", retention="1 week", level="INFO")
            return loguru_logger
        elif self.logger_type == "logfire":
            if not logfire_logger:
                raise ImportError("logfire is not installed. Run 'pip install logfire' or use loguru.")
            logfire_logger.configure(
                send_to_logfire=False,  # Disable cloud; log to file
                file_path=log_file,
                min_log_level="INFO"
            )
            return logfire_logger
        else:
            raise ValueError(f"Unsupported logger_type: {self.logger_type}. Use 'loguru' or 'logfire'.")

    def _load_encryption_key(self) -> Optional[str]:
        """Load encryption key from .env file or environment variable."""
        if self.env_key_name:
            load_dotenv()
            key = os.environ.get(self.env_key_name)
            if not key:
                raise ValueError(f"Encryption key '{self.env_key_name}' not found in environment variables")
            return key
        return None

    def _execute_sql_from_file(self, file_path: str):
        """Load and execute SQL from a file."""
        sql_path = Path(file_path)
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {sql_path}")
        sql = sql_path.read_text().strip()
        self.con.execute(sql)
        self.logger.info(f"Executed SQL from file: {sql_path}")

    def _connect(self):
        """Connect to DuckDB and initialize masking_rules table from .sql files."""
        try:
            self.con = duckdb.connect()
            if self.encryption_key:
                self.con.execute("INSTALL httpfs; LOAD httpfs;")
                self.con.execute(
                    f"ATTACH DATABASE '{self.db_path}' AS main_db (ENCRYPTION_KEY '{self.encryption_key}')"
                )
                self.con.execute("USE main_db;")
                self.logger.info(f"Attached encrypted database: {self.db_path}")
            else:
                self.con = duckdb.connect(str(self.db_path))
                self.logger.info(f"Connected to unencrypted database: {self.db_path}")

            # Initialize masking_rules from external .sql files
            self._execute_sql_from_file('create_masking_rules.sql')
            self._execute_sql_from_file('insert_default_rules.sql')
        except duckdb.IOException as e:
            self.logger.error(f"Failed to attach database: {e}")
            raise ValueError(f"Database connection failed: {e}")
        except FileNotFoundError as e:
            self.logger.error(f"SQL file error: {e}")
            raise

    def extract(self, data_url: str, columns: Optional[list] = None):
        """Extract data from CSV/Parquet over HTTPS or local, selecting columns."""
        if self.use_https and not data_url.startswith("https://"):
            raise ValueError("URL must start with https:// for secure data transfer")
        try:
            reader_func = "read_csv_auto"  # Swap to "read_parquet" for Parquet
            columns_str = "*" if not columns else ", ".join(columns)
            self.con.execute(
                f"CREATE OR REPLACE TEMP TABLE staging AS SELECT {columns_str} FROM {reader_func}('{data_url}')"
            )
            self.logger.info(f"Extracted data from: {data_url} with columns: {columns_str}")
        except Exception as e:
            self.logger.error(f"Extraction failed for {data_url}: {e}")
            raise ValueError(f"Failed to extract data: {e}")

    def transform(self):
        """Transform: apply masking rules from metadata table and filter."""
        rules = self.con.execute("SELECT column_name, masking_type, param FROM masking_rules").fetchall()
        self.logger.info(f"Fetched masking rules: {rules}")

        select_clauses = []
        for column, masking_type, param in rules:
            if masking_type == "INITIAL":
                select_clauses.append(f"CONCAT(SUBSTR({column}, 1, 1), '***') AS masked_{column.lower()}")
            elif masking_type == "HASH":
                select_clauses.append(f"MD5({column}) AS masked_{column.lower()}")
            elif masking_type == "ROUND" and param:
                select_clauses.append(f"ROUND({column} / {param}) * {param} AS masked_{column.lower()}")
            else:
                select_clauses.append(f"{column} AS masked_{column.lower()}")
        all_columns = self.con.execute("PRAGMA table_info('staging')").fetchall()
        for col in all_columns:
            if col[1] not in [r[0] for r in rules]:
                select_clauses.append(f"{col[1]} AS {col[1].lower()}")

        select_clause = ", ".join(select_clauses)
        query = f"""
            CREATE OR REPLACE TEMP TABLE filtered AS 
            SELECT {select_clause}
            FROM staging 
            WHERE Age > 21
        """
        self.con.execute(query)
        self.logger.info(f"Transformed data with dynamic masking: {select_clause}")

    def load(self):
        """Load transformed data into permanent table."""
        self.con.execute("CREATE OR REPLACE TABLE users AS SELECT * FROM filtered")
        self.logger.info("Loaded data into users table")

    def query(self, sql: str):
        """Execute a query and log it."""
        self.logger.info(f"Executing query: {sql}")
        try:
            return self.con.execute(sql).fetchall()
        except Exception as e:
            self.logger.error(f"Query failed: {sql}, Error: {e}")
            raise

    def get_user(self, user_id: int):
        """Support GDPR right to access."""
        return self.query(f"SELECT * FROM users WHERE id = {user_id}")

    def update_user(self, user_id: int, masked_name: str, masked_age: int):
        """Support GDPR right to rectification."""
        self.con.execute("UPDATE users SET masked_name = ?, masked_age = ? WHERE id = ?", (masked_name, masked_age, user_id))
        self.logger.info(f"Updated user ID {user_id}")

    def delete_user(self, user_id: int):
        """Support GDPR right to erasure."""
        self.con.execute("DELETE FROM users WHERE id = ?", (user_id,))
        self.logger.info(f"Deleted user ID {user_id}")

    def purge_old_data(self, retention_days: int):
        """Enforce data minimization (no-op for Titanic dataset)."""
        self.logger.info(f"Purged data older than {retention_days} days (no-op for this dataset)")

    def close(self):
        """Close the connection."""
        if self.con:
            self.con.close()
            self.logger.info("Database connection closed")

# Example usage with Titanic CSV over HTTPS
if __name__ == "__main__":
    try:
        # Switch between 'loguru' and 'logfire'
        processor = DataSafeDBProcessor('secure_data.duckdb', env_key_name='DUCKDB_KEY', use_https=True, logger_type="loguru")
        titanic_url = 'https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv'
        processor.extract(titanic_url, columns=['PassengerId', 'Name', 'Age', 'Sex', 'Survived'])
        processor.transform()
        processor.load()
        results = processor.query("SELECT * FROM users LIMIT 5")
        print("Sample masked and filtered users (age > 21):", results)
        print("User 1 data:", processor.get_user(1))
        processor.update_user(1, "A***", 30)
        processor.purge_old_data(30)  # No-op
        processor.delete_user(3)
        rules = processor.query("SELECT * FROM masking_rules")
        print("Masking rules:", rules)
        processor.close()
    except Exception as e:
        print(f"Error: {e}")
        if processor.logger:
            processor.logger.error(f"Script error: {e}")
```