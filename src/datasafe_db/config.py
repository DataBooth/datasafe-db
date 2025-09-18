"""
Configuration management for DataSafe DB.

This module provides configuration loading from TOML files with fallback
support for older Python versions.
"""

import sys
from pathlib import Path
from typing import Any, Dict, Optional, Union

# Use tomllib for Python 3.11+ with fallback to toml package
if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import toml as tomllib
    except ImportError:
        try:
            import toml as tomllib
        except ImportError:
            raise ImportError(
                "TOML support requires either Python 3.11+ or the 'toml' package. "
                "Install with: uv add toml"
            )


class DataSafeConfig:
    """Configuration manager for DataSafe DB operations."""
    
    def __init__(self, config_path: Union[str, Path]) -> None:
        """
        Initialise configuration from TOML file.
        
        Args:
            config_path: Path to TOML configuration file
            
        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config file is invalid
        """
        self.config_path = Path(config_path)
        if not self.config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
            
        self.config = self._load_config()
        self._validate_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from TOML file."""
        try:
            if sys.version_info >= (3, 11):
                with open(self.config_path, 'rb') as f:
                    return tomllib.load(f)
            else:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    return tomllib.load(f)
        except Exception as e:
            raise ValueError(f"Failed to parse TOML configuration: {e}") from e
    
    def _validate_config(self) -> None:
        """Validate required configuration sections."""
        required_sections = ['dataset', 'database', 'processing']
        
        for section in required_sections:
            if section not in self.config:
                raise ValueError(f"Missing required configuration section: {section}")
    
    @property
    def dataset_name(self) -> str:
        """Get dataset name."""
        return self.config['dataset']['name']
    
    @property
    def dataset_url(self) -> str:
        """Get dataset URL."""
        return self.config['dataset']['url']
    
    @property
    def dataset_columns(self) -> Optional[list]:
        """Get dataset columns to extract."""
        return self.config['dataset'].get('columns')
    
    @property
    def dataset_reader(self) -> str:
        """Get dataset reader function."""
        return self.config['dataset'].get('reader', 'read_csv_auto')
    
    @property
    def db_path(self) -> str:
        """Get database path."""
        return self.config['database']['path']
    
    @property
    def encryption_key_env(self) -> Optional[str]:
        """Get encryption key environment variable name."""
        return self.config['database'].get('encryption_key_env')
    
    @property
    def use_https(self) -> bool:
        """Whether to enforce HTTPS."""
        return self.config['database'].get('use_https', False)
    
    @property
    def logger_type(self) -> str:
        """Get logger type."""
        return self.config['processing'].get('logger', 'loguru')
    
    @property
    def sql_dir(self) -> str:
        """Get SQL directory path."""
        sql_dir = self.config['processing'].get('sql_dir', f'sql/{self.dataset_name}')
        return str(Path(sql_dir))
    
    @property
    def user_id_column(self) -> str:
        """Get user ID column name."""
        return self.config['processing'].get('user_id_column', 'id')
    
    @property
    def transformation_config(self) -> Dict[str, Any]:
        """Get transformation configuration."""
        return self.config.get('transformation', {})
    
    @property
    def masking_rules_file(self) -> str:
        """Get masking rules SQL file name."""
        return self.config['processing'].get('masking_rules_file', 'create_masking_rules.sql')
    
    @property
    def default_rules_file(self) -> str:
        """Get default rules SQL file name."""
        return self.config['processing'].get('default_rules_file', 'insert_default_rules.sql')
    
    @property
    def extract_sql_file(self) -> Optional[str]:
        """Get extract SQL file name if specified."""
        return self.config['processing'].get('extract_sql_file')
    
    @property
    def transform_sql_file(self) -> Optional[str]:
        """Get transform SQL file name if specified."""
        return self.config['processing'].get('transform_sql_file')
    
    @property
    def load_sql_file(self) -> Optional[str]:
        """Get load SQL file name if specified."""
        return self.config['processing'].get('load_sql_file')
    
    def get_sql_template_vars(self) -> Dict[str, Any]:
        """
        Get variables for SQL template substitution.
        
        Returns:
            Dictionary of variables that can be used in SQL templates
        """
        return {
            'dataset_name': self.dataset_name,
            'dataset_url': self.dataset_url,
            'columns': ', '.join(self.dataset_columns) if self.dataset_columns else '*',
            'user_id_column': self.user_id_column,
            'reader_func': self.dataset_reader,
            **self.transformation_config
        }
    
    def get_full_sql_path(self, filename: str) -> Path:
        """
        Get full path to SQL file in the dataset's SQL directory.
        
        Args:
            filename: SQL filename (with or without .sql extension)
            
        Returns:
            Full path to SQL file
        """
        if not filename.endswith('.sql'):
            filename += '.sql'
        return Path(self.sql_dir) / filename
    
    @classmethod
    def from_dataset(cls, dataset_name: str, config_dir: str = "configs") -> "DataSafeConfig":
        """
        Load configuration for a specific dataset.
        
        Args:
            dataset_name: Name of the dataset configuration
            config_dir: Directory containing config files
            
        Returns:
            DataSafeConfig instance
        """
        config_path = Path(config_dir) / f"{dataset_name}.toml"
        return cls(config_path)


def load_config(config_path: Union[str, Path]) -> DataSafeConfig:
    """
    Convenience function to load configuration.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        DataSafeConfig instance
    """
    return DataSafeConfig(config_path)