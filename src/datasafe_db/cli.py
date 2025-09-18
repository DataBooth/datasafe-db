"""Command-line interface for DataSafe DB."""

import sys
from pathlib import Path
from typing import Optional

import click

from . import DataSafeDBProcessor, __version__
from .config import DataSafeConfig, load_config
from .security import SecurityError


@click.group()
@click.version_option(version=__version__, prog_name="datasafe-db")
@click.pass_context
def cli(ctx):
    """🛡️  DataSafe DB - Secure data processing with DuckDB encryption and GDPR compliance"""
    ctx.ensure_object(dict)


@cli.command()
@click.argument('dataset', required=True)
@click.option('--config-dir', '-c', default='configs', help='Configuration directory')
@click.option('--url', '-u', help='Override dataset URL')
@click.option('--query', '-q', help='SQL query to execute after processing')
@click.option('--sample', '-s', default=5, help='Number of sample results to show')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
def process(dataset: str, config_dir: str, url: Optional[str], query: Optional[str], sample: int, verbose: bool):
    """
    Process a dataset using its configuration.
    
    DATASET: Name of the dataset configuration (e.g., 'titanic', 'healthcare', 'census')
    
    Examples:
    \b
      datasafe-db process titanic
      datasafe-db process healthcare --verbose
      datasafe-db process census --query "SELECT COUNT(*) FROM users"
    """
    try:
        if verbose:
            click.echo(f"🔧 Loading configuration for dataset: {dataset}")
            
        # Load config-driven processor
        processor = DataSafeDBProcessor.from_dataset(dataset, config_dir)
        
        with processor:
            click.echo(f"📊 Processing dataset: {dataset}")
            
            # Extract
            click.echo("📡 Extracting data...")
            processor.extract(url)
            
            # Transform  
            click.echo("🎭 Applying data masking and transformation...")
            processor.transform()
            
            # Load
            click.echo("💾 Loading processed data...")
            processor.load()
            
            click.echo("✅ Data processing completed!")
            
            # Show sample results
            if sample > 0:
                click.echo(f"\n📋 Sample results ({sample} rows):")
                sample_results = processor.query(f"SELECT * FROM users LIMIT {sample}")
                for i, row in enumerate(sample_results, 1):
                    click.echo(f"  {i}. {row}")
            
            # Execute custom query
            if query:
                click.echo(f"\n🔍 Executing query: {query}")
                results = processor.query(query)
                click.echo(f"Query results ({len(results)} rows):")
                for row in results:
                    click.echo(f"  {row}")
            
            # Show stats
            total_users = processor.query("SELECT COUNT(*) FROM users")[0][0]
            click.echo(f"\n📈 Total processed records: {total_users}")
            
            if verbose:
                # Show masking rules
                rules = processor.query("SELECT * FROM masking_rules")
                click.echo(f"\n🎯 Active masking rules ({len(rules)} rules):")
                for rule in rules:
                    column, mask_type, param = rule
                    param_str = f" (param: {param})" if param else ""
                    click.echo(f"  • {column}: {mask_type}{param_str}")
    
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument('config_file', required=True)
@click.option('--query', '-q', help='SQL query to execute after processing')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
def run(config_file: str, query: Optional[str], verbose: bool):
    """
    Process data using a specific configuration file.
    
    CONFIG_FILE: Path to TOML configuration file
    
    Examples:
    \b
      datasafe-db run configs/titanic.toml
      datasafe-db run my_config.toml --verbose
    """
    try:
        if verbose:
            click.echo(f"🔧 Loading configuration: {config_file}")
            
        # Load from specific config file
        processor = DataSafeDBProcessor.from_config(config_file)
        
        with processor:
            config_path = Path(config_file)
            click.echo(f"📊 Processing with config: {config_path.name}")
            
            # Full ETL pipeline
            click.echo("📡 Extracting data...")
            processor.extract()
            
            click.echo("🎭 Transforming data...")
            processor.transform()
            
            click.echo("💾 Loading data...")
            processor.load()
            
            click.echo("✅ Processing completed!")
            
            # Execute custom query
            if query:
                click.echo(f"\n🔍 Executing query: {query}")
                results = processor.query(query)
                click.echo(f"Results ({len(results)} rows):")
                for row in results:
                    click.echo(f"  {row}")
    
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--config-dir', '-c', default='configs', help='Configuration directory')
def list_datasets(config_dir: str):
    """
    List available dataset configurations.
    """
    config_path = Path(config_dir)
    if not config_path.exists():
        click.echo(f"❌ Configuration directory not found: {config_dir}", err=True)
        sys.exit(1)
    
    toml_files = list(config_path.glob('*.toml'))
    if not toml_files:
        click.echo(f"📂 No configuration files found in: {config_dir}")
        return
    
    click.echo(f"📋 Available datasets in {config_dir}:")
    for toml_file in sorted(toml_files):
        dataset_name = toml_file.stem
        try:
            config = load_config(toml_file)
            description = config.config.get('dataset', {}).get('description', 'No description')
            click.echo(f"  • {dataset_name}: {description}")
        except Exception:
            click.echo(f"  • {dataset_name}: (invalid config)")


@cli.command()
@click.argument('dataset', required=True)
@click.option('--config-dir', '-c', default='configs', help='Configuration directory')
def validate(dataset: str, config_dir: str):
    """
    Validate a dataset configuration and its SQL files.
    
    DATASET: Name of the dataset to validate
    """
    try:
        click.echo(f"🔍 Validating dataset: {dataset}")
        
        # Load configuration
        config = DataSafeConfig.from_dataset(dataset, config_dir)
        click.echo(f"✅ Configuration loaded: {config.dataset_name}")
        
        # Check SQL directory
        sql_dir = Path(config.sql_dir)
        if not sql_dir.exists():
            click.echo(f"❌ SQL directory not found: {sql_dir}", err=True)
            sys.exit(1)
        
        # Check required SQL files
        required_files = ['create_masking_rules.sql', 'insert_default_rules.sql']
        if config.extract_sql_file:
            required_files.append(config.extract_sql_file)
        if config.transform_sql_file:
            required_files.append(config.transform_sql_file)
        if config.load_sql_file:
            required_files.append(config.load_sql_file)
        
        for sql_file in required_files:
            sql_path = sql_dir / sql_file
            if sql_path.exists():
                click.echo(f"✅ SQL file found: {sql_file}")
            else:
                click.echo(f"❌ SQL file missing: {sql_file}", err=True)
        
        # Validate template variables
        template_vars = config.get_sql_template_vars()
        click.echo(f"📋 Template variables: {len(template_vars)} vars")
        
        click.echo(f"🎉 Validation completed for dataset: {dataset}")
        
    except Exception as e:
        click.echo(f"❌ Validation failed: {e}", err=True)
        sys.exit(1)


def main():
    """Entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()
