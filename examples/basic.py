#!/usr/bin/env python3
"""
Basic example demonstrating DataSafe DB with the Titanic dataset.

This example shows how to:
1. Set up the processor with encryption
2. Extract data from a public HTTPS source
3. Apply data masking and transformation
4. Query the results
5. Demonstrate GDPR compliance features

Requirements:
- Set DUCKDB_KEY environment variable with your encryption key
- Ensure SQL files are in the sql/ directory
"""

import os
from pathlib import Path

from datasafe_db import DataSafeDBProcessor, ConfigurationError, DatabaseError


def main():
    """Run the basic example."""
    # Configuration
    titanic_url = 'https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv'
    columns_to_extract = ['PassengerId', 'Name', 'Age', 'Sex', 'Survived']
    
    print("🛡️  DataSafe DB - Basic Example")
    print("=" * 40)
    
    try:
        # Check if encryption key is available
        if not os.environ.get('DUCKDB_KEY'):
            print("⚠️  Warning: DUCKDB_KEY not set - using unencrypted database")
            print("   Set DUCKDB_KEY environment variable for encryption")
            key_name = None
        else:
            print("🔐 Using encrypted database")
            key_name = 'DUCKDB_KEY'
        
        # Initialize processor with context manager
        with DataSafeDBProcessor(
            db_path='secure_data.duckdb',
            env_key_name=key_name,
            use_https=True,
            logger_type='loguru'
        ) as processor:
            
            print(f"📡 Extracting data from: {titanic_url}")
            processor.extract(titanic_url, columns=columns_to_extract)
            
            print("🎭 Applying data masking and transformation...")
            processor.transform()
            
            print("💾 Loading processed data...")
            processor.load()
            
            print("✅ Data processing completed!")
            print()
            
            # Show sample results
            print("📊 Sample Results (first 5 masked records):")
            sample_results = processor.query("SELECT * FROM users LIMIT 5")
            for i, row in enumerate(sample_results, 1):
                print(f"  {i}. {row}")
            print()
            
            # Show masking rules
            print("🎯 Active Masking Rules:")
            rules = processor.query("SELECT * FROM masking_rules")
            for rule in rules:
                column, mask_type, param = rule
                param_str = f" (param: {param})" if param else ""
                print(f"  • {column}: {mask_type}{param_str}")
            print()
            
            # Demonstrate GDPR features
            print("📋 GDPR Compliance Demo:")
            
            # Right to access
            print("  → Right to Access (get user 1):")
            user_data = processor.get_user(1)
            if user_data:
                print(f"    {user_data[0]}")
            else:
                print("    User not found")
            
            # Right to rectification (update)
            if user_data:
                print("  → Right to Rectification (updating user 1):")
                processor.update_user(1, "U***", 25)
                updated_data = processor.get_user(1)
                if updated_data:
                    print(f"    Updated: {updated_data[0]}")
            
            # Data minimization
            print("  → Data Minimization (purge old data):")
            processor.purge_old_data(30)
            
            # Show final statistics
            total_users = processor.query("SELECT COUNT(*) FROM users")[0][0]
            print(f"📈 Total processed users: {total_users}")
            print()
            
    except ConfigurationError as e:
        print(f"❌ Configuration Error: {e}")
        return 1
        
    except DatabaseError as e:
        print(f"❌ Database Error: {e}")
        return 1
        
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        return 1
    
    print("🎉 Example completed successfully!")
    print("📝 Check 'duckdb_audit.log' for detailed audit trail")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())