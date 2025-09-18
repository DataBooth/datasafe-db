"""
Security module for DataSafe DB.

This module provides SQL injection protection, template validation,
and safe parameter handling using sqlglot for SQL parsing and validation.
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Set
from urllib.parse import urlparse

import sqlglot
from sqlglot import parse_one, TokenError, ParseError


class SecurityError(Exception):
    """Raised when a security validation fails."""
    pass


class SQLSecurityValidator:
    """SQL security validator using sqlglot for safe SQL operations."""
    
    # Allowed DuckDB reader functions
    ALLOWED_READERS = {
        'read_csv',
        'read_parquet', 
        'read_json',
    }
    
    # Allowed DuckDB functions for data processing
    ALLOWED_FUNCTIONS = {
        # String functions
        'CONCAT', 'SUBSTR', 'SUBSTRING', 'LENGTH', 'UPPER', 'LOWER', 'TRIM',
        'LEFT', 'RIGHT', 'REPLACE', 'SPLIT_PART',
        # Math functions  
        'ROUND', 'FLOOR', 'CEIL', 'ABS', 'MOD', 'POWER', 'SQRT',
        # Aggregation
        'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'STDDEV',
        # Hashing (for masking)
        'MD5', 'SHA256', 'HASH',
        # Date functions
        'DATE_TRUNC', 'EXTRACT', 'AGE',
        # Conditional
        'CASE', 'COALESCE', 'NULLIF', 'GREATEST', 'LEAST',
        # Type conversion
        'CAST', 'TRY_CAST',
        # Window functions
        'ROW_NUMBER', 'RANK', 'DENSE_RANK', 'LAG', 'LEAD',
    }
    
    # Dangerous SQL keywords that should be restricted
    DANGEROUS_KEYWORDS = {
        'DROP', 'TRUNCATE', 'ALTER', 'GRANT', 'REVOKE',
        'EXEC', 'EXECUTE', 'CALL', 'IMPORT', 'EXPORT',
        'ATTACH', 'DETACH', 'PRAGMA',  # DuckDB specific
    }
    
    # Allow DELETE for GDPR compliance (right to erasure)
    # Allow UPDATE for GDPR compliance (right to rectification)
    
    # Trusted URL domains for datasets
    TRUSTED_DOMAINS = {
        'raw.githubusercontent.com',
        'github.com',
        'archive.ics.uci.edu',
        'www.kaggle.com',
        'data.gov',
        'data.gov.uk',
        'opendata.aws',
    }
    
    def __init__(self, strict_mode: bool = True):
        """
        Initialise the SQL security validator.
        
        Args:
            strict_mode: If True, applies stricter validation rules
        """
        self.strict_mode = strict_mode
    
    def validate_sql_template(self, sql_template: str, template_vars: Dict[str, Any]) -> str:
        """
        Validate and safely substitute SQL template variables.
        
        Args:
            sql_template: SQL template string with {placeholder} variables
            template_vars: Dictionary of variables for substitution
            
        Returns:
            Safely substituted SQL string
            
        Raises:
            SecurityError: If validation fails
        """
        # First validate the template structure
        self._validate_template_structure(sql_template)
        
        # Validate and sanitise template variables
        safe_vars = self._validate_template_vars(template_vars)
        
        # Perform substitution
        try:
            substituted_sql = sql_template.format(**safe_vars)
        except KeyError as e:
            raise SecurityError(f"Missing template variable: {e}")
        except Exception as e:
            raise SecurityError(f"Template substitution failed: {e}")
        
        # Validate the final SQL
        self._validate_sql_safety(substituted_sql)
        
        return substituted_sql
    
    def _validate_template_structure(self, sql_template: str) -> None:
        """Validate the basic structure of the SQL template."""
        # Check for basic SQL injection patterns in template
        dangerous_patterns = [
            r'--[^\r\n]*',  # SQL comments
            r'/\*.*?\*/',   # Multi-line comments
            r';\s*\w+',     # Multiple statements
            r'\b(UNION|union)\b.*\b(SELECT|select)\b',  # Union-based injection
        ]
        
        for pattern in dangerous_patterns:
            if re.search(pattern, sql_template, re.IGNORECASE | re.DOTALL):
                raise SecurityError(f"Dangerous SQL pattern detected in template: {pattern}")
    
    def _validate_template_vars(self, template_vars: Dict[str, Any]) -> Dict[str, str]:
        """Validate and sanitise template variables."""
        safe_vars = {}
        
        for key, value in template_vars.items():
            if key == 'reader_func':
                safe_vars[key] = self._validate_reader_function(str(value))
            elif key == 'dataset_url':
                safe_vars[key] = self._validate_url(str(value))
            elif key == 'columns':
                safe_vars[key] = self._validate_columns(str(value))
            elif key in ['dataset_name', 'user_id_column']:
                safe_vars[key] = self._validate_identifier(str(value))
            else:
                # For other variables, basic sanitisation
                safe_vars[key] = self._sanitise_value(str(value))
        
        return safe_vars
    
    def _validate_reader_function(self, reader_func: str) -> str:
        """Validate DuckDB reader function name."""
        if reader_func not in self.ALLOWED_READERS:
            raise SecurityError(f"Unsafe reader function: {reader_func}")
        
        return reader_func
    
    def _validate_url(self, url: str) -> str:
        """Validate URL safety."""
        try:
            parsed = urlparse(url)
        except Exception:
            raise SecurityError(f"Invalid URL format: {url}")
        
        # Must be HTTPS
        if parsed.scheme != 'https':
            raise SecurityError(f"Only HTTPS URLs are allowed: {url}")
        
        # Check against trusted domains
        if self.strict_mode and parsed.netloc not in self.TRUSTED_DOMAINS:
            raise SecurityError(f"Untrusted domain: {parsed.netloc}")
        
        # Basic URL sanitisation - remove dangerous characters
        if any(char in url for char in ["'", '"', ';', '--']):
            raise SecurityError(f"URL contains dangerous characters: {url}")
        
        return url
    
    def _validate_columns(self, columns: str) -> str:
        """Validate column list."""
        if columns == '*':
            return columns
        
        # Split and validate each column
        column_list = [col.strip() for col in columns.split(',')]
        validated_columns = []
        
        for col in column_list:
            validated_col = self._validate_identifier(col)
            validated_columns.append(validated_col)
        
        return ', '.join(validated_columns)
    
    def _validate_identifier(self, identifier: str) -> str:
        """Validate SQL identifier (table name, column name, etc.)."""
        # Basic identifier pattern: letters, numbers, underscores, hyphens
        if not re.match(r'^[a-zA-Z][a-zA-Z0-9_-]*$', identifier):
            raise SecurityError(f"Invalid identifier format: {identifier}")
        
        # Check it's not a SQL keyword
        if identifier.upper() in self.DANGEROUS_KEYWORDS:
            raise SecurityError(f"Identifier cannot be a reserved keyword: {identifier}")
        
        return identifier
    
    def _sanitise_value(self, value: str) -> str:
        """Basic sanitisation for template values."""
        # Remove or escape dangerous characters
        dangerous_chars = ["'", '"', ';', '--', '/*', '*/']
        
        for char in dangerous_chars:
            if char in value:
                raise SecurityError(f"Value contains dangerous characters: {value}")
        
        return value
    
    def _validate_sql_safety(self, sql: str) -> None:
        """Validate the final SQL using sqlglot."""
        try:
            # Parse the SQL to check for syntax and structure
            parsed = parse_one(sql, dialect='duckdb')
            
            # Check for dangerous operations
            self._check_sql_operations(parsed)
            
        except (TokenError, ParseError) as e:
            raise SecurityError(f"Invalid SQL syntax: {e}")
        except Exception as e:
            raise SecurityError(f"SQL validation failed: {e}")
    
    def _check_sql_operations(self, parsed_sql) -> None:
        """Check parsed SQL for dangerous operations."""
        # Convert to string and check for dangerous keywords
        sql_str = str(parsed_sql).upper()
        
        # Check for multiple statements (semicolon followed by SQL)
        if ';' in sql_str and any(keyword in sql_str.split(';')[1] for keyword in ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'DROP'] if sql_str.split(';')[1].strip()):
            raise SecurityError("Multiple SQL statements detected - potential injection")
        
        for keyword in self.DANGEROUS_KEYWORDS:
            if keyword in sql_str:
                raise SecurityError(f"Dangerous SQL operation detected: {keyword}")
    
    def validate_parameterised_query(self, sql: str, params: tuple = ()) -> None:
        """
        Validate a parameterised query for safety.
        
        Args:
            sql: SQL string with ? placeholders
            params: Parameters for the query
        """
        # Ensure no template variables remain
        if '{' in sql or '}' in sql:
            raise SecurityError("Template variables found in parameterised query")
        
        # Check parameter count matches placeholders
        placeholder_count = sql.count('?')
        if len(params) != placeholder_count:
            raise SecurityError(f"Parameter count mismatch: {len(params)} params, {placeholder_count} placeholders")
        
        # Validate the SQL structure
        self._validate_sql_safety(sql)


def create_security_validator(strict_mode: bool = True) -> SQLSecurityValidator:
    """
    Create a SQL security validator instance.
    
    Args:
        strict_mode: Whether to use strict validation
        
    Returns:
        SQLSecurityValidator instance
    """
    return SQLSecurityValidator(strict_mode=strict_mode)