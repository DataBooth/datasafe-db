"""
DataSafeDBProcessor - Secure data processing with DuckDB encryption and GDPR compliance.

This module provides the main DataSafeDBProcessor class for handling sensitive data
with encryption, masking, and audit logging capabilities.
"""

import os
from pathlib import Path
from typing import Any, List, Optional, Tuple, Union

import duckdb
from dotenv import load_dotenv

# Import logging libraries conditionally
try:
    from loguru import logger as loguru_logger
except ImportError:
    loguru_logger = None

try:
    import logfire as logfire_logger
except ImportError:
    logfire_logger = None


class DataSafeDBProcessorError(Exception):
    """Base exception for DataSafeDBProcessor errors."""
    pass


class ConfigurationError(DataSafeDBProcessorError):
    """Raised when there's a configuration issue."""
    pass


class DatabaseError(DataSafeDBProcessorError):
    """Raised when there's a database operation error."""
    pass


class DataSafeDBProcessor:
    """
    Secure data processor using DuckDB's native encryption with GDPR compliance features.
    
    This class provides a privacy-focused framework for extracting, transforming, and
    loading (ETL) data into an encrypted DuckDB database, with dynamic data masking
    and robust audit logging.
    
    Features:
    - AES-256-GCM encryption for data at rest
    - Dynamic data masking based on configurable rules
    - Secure HTTPS data loading
    - GDPR compliance support (access, rectification, erasure)
    - Flexible logging with loguru or logfire
    - External SQL configuration files
    """
    
    def __init__(
        self,
        db_path: Union[str, Path],
        env_key_name: Optional[str] = None,
        use_https: bool = False,
        logger_type: str = "loguru",
        sql_dir: Union[str, Path] = "sql",
    ) -> None:
        """
        Initialise the DataSafeDBProcessor.
        
        Args:
            db_path: Path to the DuckDB database file
            env_key_name: Name of environment variable containing encryption key
            use_https: Whether to enforce HTTPS for data sources
            logger_type: Type of logger to use ("loguru" or "logfire")
            sql_dir: Directory containing SQL configuration files
            
        Raises:
            ConfigurationError: If configuration is invalid
            DatabaseError: If database connection fails
        """
        self.db_path = Path(db_path).resolve()
        self.sql_dir = Path(sql_dir).resolve()
        
        # Validate paths
        if not self.db_path.parent.exists():
            raise ConfigurationError(
                f"Database parent directory does not exist: {self.db_path.parent}"
            )
            
        self.env_key_name = env_key_name
        self.encryption_key = self._load_encryption_key()
        self.use_https = use_https
        self.logger_type = logger_type.lower()
        
        # Set up logging
        self.logger = self._setup_logger()
        
        # Database connection
        self.con: Optional[duckdb.DuckDBPyConnection] = None
        
        # Connect to database and initialise
        self._connect()
        
    def _setup_logger(self) -> Union[Any, None]:
        """Configure the chosen logger (loguru or logfire)."""
        log_file = "duckdb_audit.log"
        
        if self.logger_type == "loguru":
            if not loguru_logger:
                raise ConfigurationError(
                    "loguru is not installed. Run 'uv add loguru' or use logfire."
                )
            # Clear default handlers and configure file logging
            loguru_logger.remove()
            loguru_logger.add(
                log_file, 
                rotation="10 MB", 
                retention="1 week", 
                level="INFO",
                format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}"
            )
            return loguru_logger
            
        elif self.logger_type == "logfire":
            if not logfire_logger:
                raise ConfigurationError(
                    "logfire is not installed. Run 'uv add logfire' or use loguru."
                )
            # Configure logfire for local file logging
            logfire_logger.configure(
                send_to_logfire=False,  # Disable cloud logging
                file_path=log_file,
                min_log_level="INFO"
            )
            return logfire_logger
            
        else:
            raise ConfigurationError(
                f"Unsupported logger_type: {self.logger_type}. Use 'loguru' or 'logfire'."
            )

    def _load_encryption_key(self) -> Optional[str]:
        """Load encryption key from environment variables."""
        if self.env_key_name:
            load_dotenv()
            key = os.environ.get(self.env_key_name)
            if not key:
                raise ConfigurationError(
                    f"Encryption key '{self.env_key_name}' not found in environment variables"
                )
            return key
        return None

    def _execute_sql_from_file(self, file_name: str) -> None:
        """
        Load and execute SQL from a file in the sql directory.
        
        Args:
            file_name: Name of the SQL file (with or without .sql extension)
            
        Raises:
            FileNotFoundError: If SQL file doesn't exist
            DatabaseError: If SQL execution fails
        """
        if not file_name.endswith('.sql'):
            file_name += '.sql'
            
        sql_path = self.sql_dir / file_name
        
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {sql_path}")
            
        try:
            sql = sql_path.read_text().strip()
            if sql:  # Only execute if file contains SQL
                self.con.execute(sql)
                self.logger.info(f"Executed SQL from file: {sql_path.name}")
        except Exception as e:
            error_msg = f"Failed to execute SQL from {sql_path.name}: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    def _connect(self) -> None:
        """Connect to DuckDB and initialise masking rules table."""
        try:
            if self.encryption_key:
                # Create connection and set up encryption
                self.con = duckdb.connect()
                self.con.execute("INSTALL httpfs; LOAD httpfs;")
                
                # Attach encrypted database
                self.con.execute(
                    f"ATTACH DATABASE '{self.db_path}' AS main_db "
                    f"(ENCRYPTION_KEY '{self.encryption_key}')"
                )
                self.con.execute("USE main_db;")
                self.logger.info(f"Attached encrypted database: {self.db_path}")
            else:
                # Unencrypted connection
                self.con = duckdb.connect(str(self.db_path))
                if self.use_https:
                    self.con.execute("INSTALL httpfs; LOAD httpfs;")
                self.logger.info(f"Connected to unencrypted database: {self.db_path}")

            # Initialise masking rules from SQL files
            self._execute_sql_from_file('create_masking_rules')
            self._execute_sql_from_file('insert_default_rules')
            
        except duckdb.Error as e:
            error_msg = f"Failed to connect to database: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    def extract(
        self, 
        data_url: str, 
        columns: Optional[List[str]] = None,
        reader_func: str = "read_csv_auto"
    ) -> None:
        """
        Extract data from CSV/Parquet source over HTTPS or local file.
        
        Args:
            data_url: URL or path to the data source
            columns: List of columns to select (None for all)
            reader_func: DuckDB reader function ("read_csv_auto" or "read_parquet")
            
        Raises:
            ConfigurationError: If HTTPS is required but URL is not HTTPS
            DatabaseError: If extraction fails
        """
        # Validate HTTPS requirement
        if self.use_https and not data_url.startswith("https://"):
            raise ConfigurationError(
                "URL must start with https:// for secure data transfer"
            )
            
        try:
            columns_str = "*" if not columns else ", ".join(columns)
            query = (
                f"CREATE OR REPLACE TEMP TABLE staging AS "
                f"SELECT {columns_str} FROM {reader_func}('{data_url}')"
            )
            
            self.con.execute(query)
            self.logger.info(f"Extracted data from: {data_url} with columns: {columns_str}")
            
        except Exception as e:
            error_msg = f"Extraction failed for {data_url}: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    def transform(self) -> None:
        """
        Transform data by applying masking rules from the masking_rules table.
        
        This method applies dynamic masking based on rules stored in the database,
        supporting INITIAL (first character + ***), HASH (MD5), and ROUND operations.
        
        Raises:
            DatabaseError: If transformation fails
        """
        try:
            # Fetch masking rules
            rules_query = "SELECT column_name, masking_type, param FROM masking_rules"
            rules = self.con.execute(rules_query).fetchall()
            self.logger.info(f"Fetched masking rules: {len(rules)} rules")

            # Build SELECT clauses for masked columns
            select_clauses = []
            masked_columns = set()
            
            for column, masking_type, param in rules:
                masked_columns.add(column)
                
                if masking_type == "INITIAL":
                    select_clauses.append(
                        f"CONCAT(SUBSTR({column}, 1, 1), '***') AS masked_{column.lower()}"
                    )
                elif masking_type == "HASH":
                    select_clauses.append(f"MD5({column}) AS masked_{column.lower()}")
                elif masking_type == "ROUND" and param:
                    select_clauses.append(
                        f"ROUND({column} / {param}) * {param} AS masked_{column.lower()}"
                    )
                else:
                    # Fallback: keep original
                    select_clauses.append(f"{column} AS masked_{column.lower()}")

            # Add non-masked columns
            all_columns_query = "PRAGMA table_info('staging')"
            all_columns = self.con.execute(all_columns_query).fetchall()
            
            for col_info in all_columns:
                col_name = col_info[1]  # Column name is at index 1
                if col_name not in masked_columns:
                    select_clauses.append(f"{col_name} AS {col_name.lower()}")

            # Build transformation query with age filter
            select_clause = ", ".join(select_clauses)
            transform_query = f"""
                CREATE OR REPLACE TEMP TABLE filtered AS 
                SELECT {select_clause}
                FROM staging 
                WHERE Age > 21
            """
            
            self.con.execute(transform_query)
            self.logger.info("Transformed data with dynamic masking and filtering")
            
        except Exception as e:
            error_msg = f"Transformation failed: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    def load(self) -> None:
        """
        Load transformed data into permanent users table.
        
        Raises:
            DatabaseError: If loading fails
        """
        try:
            self.con.execute("CREATE OR REPLACE TABLE users AS SELECT * FROM filtered")
            self.logger.info("Loaded data into users table")
        except Exception as e:
            error_msg = f"Loading failed: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    def query(self, sql: str) -> List[Tuple[Any, ...]]:
        """
        Execute a SQL query and return results.
        
        Args:
            sql: SQL query to execute
            
        Returns:
            List of tuples containing query results
            
        Raises:
            DatabaseError: If query execution fails
        """
        self.logger.info(f"Executing query: {sql}")
        try:
            return self.con.execute(sql).fetchall()
        except Exception as e:
            error_msg = f"Query failed: {sql}, Error: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    # GDPR Compliance Methods
    
    def get_user(self, user_id: int) -> List[Tuple[Any, ...]]:
        """
        Support GDPR right to access - retrieve user data.
        
        Args:
            user_id: User identifier
            
        Returns:
            List of tuples containing user data
        """
        return self.query(f"SELECT * FROM users WHERE passengerid = {user_id}")

    def update_user(self, user_id: int, masked_name: str, masked_age: int) -> None:
        """
        Support GDPR right to rectification - update user data.
        
        Args:
            user_id: User identifier
            masked_name: New masked name value
            masked_age: New masked age value
        """
        try:
            self.con.execute(
                "UPDATE users SET masked_name = ?, masked_age = ? WHERE passengerid = ?",
                (masked_name, masked_age, user_id)
            )
            self.logger.info(f"Updated user ID {user_id}")
        except Exception as e:
            error_msg = f"Failed to update user {user_id}: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    def delete_user(self, user_id: int) -> None:
        """
        Support GDPR right to erasure - delete user data.
        
        Args:
            user_id: User identifier to delete
        """
        try:
            self.con.execute("DELETE FROM users WHERE passengerid = ?", (user_id,))
            self.logger.info(f"Deleted user ID {user_id}")
        except Exception as e:
            error_msg = f"Failed to delete user {user_id}: {e}"
            self.logger.error(error_msg)
            raise DatabaseError(error_msg) from e

    def purge_old_data(self, retention_days: int) -> None:
        """
        Enforce data minimisation by purging old data.
        
        Args:
            retention_days: Number of days to retain data
            
        Note:
            This is a placeholder implementation for datasets without timestamps.
            Override or extend for specific use cases.
        """
        self.logger.info(
            f"Purged data older than {retention_days} days (no-op for this dataset)"
        )

    def close(self) -> None:
        """Close the database connection and clean up resources."""
        if self.con:
            self.con.close()
            self.con = None
            self.logger.info("Database connection closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - ensures connection is closed."""
        self.close()