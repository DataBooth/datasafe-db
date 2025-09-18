"""
DataSafeDBProcessor - Secure data processing with DuckDB encryption and GDPR compliance.

This module provides the main DataSafeDBProcessor class for handling sensitive data
with encryption, masking, and audit logging capabilities.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import duckdb
from dotenv import load_dotenv

from .config import DataSafeConfig
from .security import create_security_validator, SecurityError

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
        config: Optional[DataSafeConfig] = None,
        # Legacy parameters for backward compatibility
        db_path: Optional[Union[str, Path]] = None,
        env_key_name: Optional[str] = None,
        use_https: Optional[bool] = None,
        logger_type: Optional[str] = None,
        sql_dir: Optional[Union[str, Path]] = None,
    ) -> None:
        """
        Initialise the DataSafeDBProcessor.
        
        Args:
            config: DataSafeConfig object (preferred method)
            
            # Legacy parameters (for backward compatibility):
            db_path: Path to the DuckDB database file
            env_key_name: Name of environment variable containing encryption key
            use_https: Whether to enforce HTTPS for data sources
            logger_type: Type of logger to use ("loguru" or "logfire")
            sql_dir: Directory containing SQL configuration files
            
        Raises:
            ConfigurationError: If configuration is invalid
            DatabaseError: If database connection fails
        """
        # Handle config-driven vs legacy initialization
        if config is not None:
            self.config = config
            self.db_path = Path(config.db_path).resolve()
            self.sql_dir = Path(config.sql_dir).resolve()
            self.env_key_name = config.encryption_key_env
            self.use_https = config.use_https
            self.logger_type = config.logger_type.lower()
        else:
            # Legacy mode - create minimal config
            if db_path is None:
                raise ConfigurationError("Either config object or db_path must be provided")
            
            self.config = None
            self.db_path = Path(db_path).resolve()
            self.sql_dir = Path(sql_dir or "sql").resolve()
            self.env_key_name = env_key_name
            self.use_https = use_https or False
            self.logger_type = (logger_type or "loguru").lower()
        
        # Validate paths
        if not self.db_path.parent.exists():
            raise ConfigurationError(
                f"Database parent directory does not exist: {self.db_path.parent}"
            )
        
        # Set up security validator
        self.security_validator = create_security_validator(strict_mode=self.use_https)
        
        # Load encryption key
        self.encryption_key = self._load_encryption_key()
        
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

    def _remove_sql_comments(self, sql: str) -> str:
        """
        Remove SQL comments from a SQL string to avoid security false positives.
        
        Args:
            sql: SQL string that may contain comments
            
        Returns:
            SQL string with comments removed
        """
        import re
        
        # Remove single-line comments (-- comment)
        sql = re.sub(r'--.*?$', '', sql, flags=re.MULTILINE)
        
        # Remove multi-line comments (/* comment */)
        sql = re.sub(r'/\*.*?\*/', '', sql, flags=re.DOTALL)
        
        # Clean up extra whitespace
        sql = re.sub(r'\s+', ' ', sql).strip()
        
        return sql
    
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

    def _execute_sql_from_file(self, file_name: str, template_vars: Optional[Dict[str, Any]] = None) -> None:
        """
        Load and execute SQL from a file with optional template substitution.
        
        Args:
            file_name: Name of the SQL file (with or without .sql extension)
            template_vars: Optional variables for template substitution
            
        Raises:
            FileNotFoundError: If SQL file doesn't exist
            DatabaseError: If SQL execution fails
            SecurityError: If SQL validation fails
        """
        if not file_name.endswith('.sql'):
            file_name += '.sql'
            
        sql_path = self.sql_dir / file_name
        
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {sql_path}")
            
        try:
            sql_template = sql_path.read_text().strip()
            if not sql_template:  # Skip empty files
                return
            
            # Remove SQL comments dynamically to avoid security false positives
            sql_template = self._remove_sql_comments(sql_template)
            
            # Apply template substitution if variables provided
            if template_vars and ('{' in sql_template and '}' in sql_template):
                sql = self.security_validator.validate_sql_template(sql_template, template_vars)
            else:
                # Still validate even without templating
                self.security_validator._validate_sql_safety(sql_template)
                sql = sql_template
            
            self.con.execute(sql)
            self.logger.info(f"Executed SQL from file: {sql_path.name}")
            
        except SecurityError as e:
            error_msg = f"Security validation failed for {sql_path.name}: {e}"
            self.logger.error(error_msg)
            raise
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

    def extract(self, data_url: Optional[str] = None) -> None:
        """
        Extract data using config-driven SQL template.
        
        Args:
            data_url: Override URL (optional, uses config if not provided)
            
        Raises:
            ConfigurationError: If configuration is invalid
            DatabaseError: If extraction fails
        """
        if self.config is None:
            raise ConfigurationError("Config-driven extract requires DataSafeConfig")
            
        # Use provided URL or config URL
        url = data_url or self.config.dataset_url
        
        # Get template variables from config
        template_vars = self.config.get_sql_template_vars()
        if data_url:
            template_vars['dataset_url'] = data_url
            
        # Execute extract SQL file with template substitution
        extract_file = self.config.extract_sql_file or 'extract.sql'
        self._execute_sql_from_file(extract_file, template_vars)
        
        self.logger.info(f"Extracted data from: {url}")

    def transform(self) -> None:
        """
        Transform data using config-driven SQL template.
        
        Raises:
            ConfigurationError: If configuration is invalid
            DatabaseError: If transformation fails
        """
        if self.config is None:
            raise ConfigurationError("Config-driven transform requires DataSafeConfig")
            
        # Get template variables from config
        template_vars = self.config.get_sql_template_vars()
        
        # Execute transform SQL file with template substitution
        transform_file = self.config.transform_sql_file or 'transform.sql'
        self._execute_sql_from_file(transform_file, template_vars)
        
        self.logger.info("Transformed data with config-driven masking and filtering")

    def load(self) -> None:
        """
        Load data using config-driven SQL template.
        
        Raises:
            ConfigurationError: If configuration is invalid
            DatabaseError: If loading fails
        """
        if self.config is None:
            # Fallback to simple load for legacy mode
            try:
                self.con.execute("CREATE OR REPLACE TABLE users AS SELECT * FROM filtered")
                self.logger.info("Loaded data into users table (legacy mode)")
                return
            except Exception as e:
                error_msg = f"Loading failed: {e}"
                self.logger.error(error_msg)
                raise DatabaseError(error_msg) from e
            
        # Get template variables from config
        template_vars = self.config.get_sql_template_vars()
        
        # Execute load SQL file with template substitution
        load_file = self.config.load_sql_file or 'load.sql'
        self._execute_sql_from_file(load_file, template_vars)
        
        self.logger.info("Loaded data using config-driven SQL")

    def query(self, sql: str, params: tuple = ()) -> List[Tuple[Any, ...]]:
        """
        Execute a SQL query and return results.
        
        Args:
            sql: SQL query to execute
            params: Parameters for parameterised queries
            
        Returns:
            List of tuples containing query results
            
        Raises:
            DatabaseError: If query execution fails
        """
        # Validate parameterised query if params provided
        if params:
            self.security_validator.validate_parameterised_query(sql, params)
        
        self.logger.info(f"Executing query: {sql} with params: {params if params else 'None'}")
        try:
            if params:
                return self.con.execute(sql, params).fetchall()
            else:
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
        id_column = self.config.user_id_column if self.config else 'passengerid'
        return self.query(f"SELECT * FROM users WHERE {id_column} = ?", (user_id,))

    def update_user(self, user_id: int, masked_name: str, masked_age: int) -> None:
        """
        Support GDPR right to rectification - update user data.
        
        Args:
            user_id: User identifier
            masked_name: New masked name value
            masked_age: New masked age value
        """
        id_column = self.config.user_id_column if self.config else 'passengerid'
        sql = f"UPDATE users SET masked_name = ?, masked_age = ? WHERE {id_column} = ?"
        params = (masked_name, masked_age, user_id)
        
        try:
            # Validate parameterised query
            self.security_validator.validate_parameterised_query(sql, params)
            self.con.execute(sql, params)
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
        id_column = self.config.user_id_column if self.config else 'passengerid'
        sql = f"DELETE FROM users WHERE {id_column} = ?"
        params = (user_id,)
        
        try:
            # Validate parameterised query
            self.security_validator.validate_parameterised_query(sql, params)
            self.con.execute(sql, params)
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
    
    @classmethod
    def from_config(cls, config_path: Union[str, Path]) -> "DataSafeDBProcessor":
        """
        Create DataSafeDBProcessor from a configuration file.
        
        Args:
            config_path: Path to TOML configuration file
            
        Returns:
            DataSafeDBProcessor instance
        """
        from .config import load_config
        config = load_config(config_path)
        return cls(config=config)
    
    @classmethod
    def from_dataset(cls, dataset_name: str, config_dir: str = "configs") -> "DataSafeDBProcessor":
        """
        Create DataSafeDBProcessor for a specific dataset.
        
        Args:
            dataset_name: Name of the dataset configuration
            config_dir: Directory containing config files
            
        Returns:
            DataSafeDBProcessor instance
        """
        from .config import DataSafeConfig
        config = DataSafeConfig.from_dataset(dataset_name, config_dir)
        return cls(config=config)
