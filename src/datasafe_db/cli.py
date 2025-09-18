"""Command-line interface for DataSafe DB."""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import DataSafeDBProcessor, __version__


def create_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="datasafe-db",
        description="Secure data processing with DuckDB encryption and GDPR compliance",
        epilog="Example: datasafe-db --db secure.duckdb --key-env DUCKDB_KEY "
               "--url https://example.com/data.csv --columns Name,Age,Sex"
    )
    
    parser.add_argument(
        "--version", 
        action="version", 
        version=f"%(prog)s {__version__}"
    )
    
    parser.add_argument(
        "--db", 
        type=str, 
        required=True,
        help="Path to DuckDB database file"
    )
    
    parser.add_argument(
        "--key-env", 
        type=str,
        help="Environment variable name containing encryption key"
    )
    
    parser.add_argument(
        "--https", 
        action="store_true",
        help="Enforce HTTPS for data sources"
    )
    
    parser.add_argument(
        "--logger", 
        choices=["loguru", "logfire"],
        default="loguru",
        help="Logger type to use (default: loguru)"
    )
    
    parser.add_argument(
        "--sql-dir", 
        type=str,
        default="sql",
        help="Directory containing SQL configuration files (default: sql)"
    )
    
    # Data processing arguments
    parser.add_argument(
        "--url", 
        type=str,
        help="URL or path to data source"
    )
    
    parser.add_argument(
        "--columns", 
        type=str,
        help="Comma-separated list of columns to extract"
    )
    
    parser.add_argument(
        "--reader", 
        choices=["read_csv_auto", "read_parquet"],
        default="read_csv_auto",
        help="DuckDB reader function (default: read_csv_auto)"
    )
    
    parser.add_argument(
        "--query", 
        type=str,
        help="SQL query to execute after processing"
    )
    
    return parser


def parse_columns(columns_str: Optional[str]) -> Optional[List[str]]:
    """Parse comma-separated columns string into list."""
    if not columns_str:
        return None
    return [col.strip() for col in columns_str.split(",") if col.strip()]


def main() -> int:
    """Main CLI entry point."""
    parser = create_parser()
    args = parser.parse_args()
    
    try:
        # Initialize processor
        processor = DataSafeDBProcessor(
            db_path=args.db,
            env_key_name=args.key_env,
            use_https=args.https,
            logger_type=args.logger,
            sql_dir=args.sql_dir
        )
        
        # Process data if URL provided
        if args.url:
            columns = parse_columns(args.columns)
            
            print(f"Extracting data from: {args.url}")
            processor.extract(args.url, columns=columns, reader_func=args.reader)
            
            print("Transforming data with masking rules...")
            processor.transform()
            
            print("Loading data into database...")
            processor.load()
            
            print("Data processing completed successfully!")
            
            # Show sample results
            sample_results = processor.query("SELECT * FROM users LIMIT 5")
            print(f"Sample results ({len(sample_results)} rows):")
            for row in sample_results:
                print(f"  {row}")
        
        # Execute custom query if provided
        if args.query:
            print(f"Executing query: {args.query}")
            results = processor.query(args.query)
            print(f"Query results ({len(results)} rows):")
            for row in results:
                print(f"  {row}")
        
        # Clean up
        processor.close()
        return 0
        
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())