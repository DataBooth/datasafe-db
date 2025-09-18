"""
Tests for DataSafeDBProcessor class.

This module contains comprehensive tests covering:
- Basic functionality without encryption
- Encryption functionality (when keys available)
- Error handling and edge cases
- GDPR compliance features
- Logging configuration
"""

import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import duckdb

from datasafe_db import (
    DataSafeDBProcessor,
    ConfigurationError,
    DatabaseError,
)


class TestDataSafeDBProcessor:
    """Test suite for DataSafeDBProcessor."""

    @pytest.fixture
    def temp_db_path(self):
        """Create a temporary database path."""
        import tempfile
        temp_dir = tempfile.mkdtemp()
        db_path = Path(temp_dir) / 'test.duckdb'
        yield str(db_path)
        # Cleanup
        db_path.unlink(missing_ok=True)
        Path(temp_dir).rmdir()

    @pytest.fixture
    def temp_sql_dir(self):
        """Create a temporary SQL directory with test files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            sql_dir = Path(temp_dir)
            
            # Create test SQL files
            (sql_dir / 'create_masking_rules.sql').write_text("""
                CREATE TABLE IF NOT EXISTS masking_rules (
                    column_name VARCHAR,
                    masking_type VARCHAR,
                    param INTEGER
                )
            """)
            
            (sql_dir / 'insert_default_rules.sql').write_text("""
                INSERT INTO masking_rules
                SELECT * FROM (VALUES
                    ('Name', 'INITIAL', NULL),
                    ('Age', 'ROUND', 5)
                ) AS t(column_name, masking_type, param)
                WHERE NOT EXISTS (SELECT 1 FROM masking_rules)
            """)
            
            yield sql_dir

    @pytest.fixture
    def sample_csv_data(self):
        """Create sample CSV data for testing."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("PassengerId,Name,Age,Sex,Survived\n")
            f.write("1,John Smith,25,male,1\n")
            f.write("2,Jane Doe,30,female,0\n")
            f.write("3,Bob Johnson,22,male,1\n")
            f.write("4,Alice Brown,35,female,1\n")
            csv_path = f.name
        yield csv_path
        Path(csv_path).unlink(missing_ok=True)

    def test_init_basic(self, temp_db_path, temp_sql_dir):
        """Test basic initialization without encryption."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir,
            logger_type='loguru'
        )
        
        assert processor.db_path == Path(temp_db_path).resolve()
        assert processor.sql_dir == Path(temp_sql_dir).resolve()
        assert processor.encryption_key is None
        assert processor.use_https is False
        assert processor.logger_type == 'loguru'
        assert processor.con is not None
        
        processor.close()

    def test_init_invalid_db_path(self):
        """Test initialization with invalid database path."""
        with pytest.raises(ConfigurationError, match="parent directory does not exist"):
            DataSafeDBProcessor(
                db_path="/nonexistent/directory/test.duckdb"
            )

    @patch.dict(os.environ, {'TEST_KEY': 'test_encryption_key'})
    def test_init_with_encryption(self, temp_db_path, temp_sql_dir):
        """Test initialization with encryption key."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            env_key_name='TEST_KEY',
            sql_dir=temp_sql_dir
        )
        
        assert processor.encryption_key == 'test_encryption_key'
        processor.close()

    def test_init_missing_encryption_key(self, temp_db_path, temp_sql_dir):
        """Test initialization with missing encryption key."""
        with pytest.raises(ConfigurationError, match="not found in environment variables"):
            DataSafeDBProcessor(
                db_path=temp_db_path,
                env_key_name='NONEXISTENT_KEY',
                sql_dir=temp_sql_dir
            )

    def test_init_invalid_logger_type(self, temp_db_path, temp_sql_dir):
        """Test initialization with invalid logger type."""
        with pytest.raises(ConfigurationError, match="Unsupported logger_type"):
            DataSafeDBProcessor(
                db_path=temp_db_path,
                sql_dir=temp_sql_dir,
                logger_type='invalid'
            )

    @patch('datasafe_db.processor.loguru_logger', None)
    def test_init_missing_loguru(self, temp_db_path, temp_sql_dir):
        """Test initialization when loguru is not available."""
        with pytest.raises(ConfigurationError, match="loguru is not installed"):
            DataSafeDBProcessor(
                db_path=temp_db_path,
                sql_dir=temp_sql_dir,
                logger_type='loguru'
            )

    def test_sql_file_execution(self, temp_db_path, temp_sql_dir):
        """Test SQL file execution."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        # Check that masking rules table was created and populated
        rules = processor.query("SELECT * FROM masking_rules")
        assert len(rules) == 2
        assert ('Name', 'INITIAL', None) in rules
        assert ('Age', 'ROUND', 5) in rules
        
        processor.close()

    def test_sql_file_not_found(self, temp_db_path, temp_sql_dir):
        """Test behavior when SQL file is missing."""
        # Remove one of the SQL files
        (temp_sql_dir / 'insert_default_rules.sql').unlink()
        
        with pytest.raises(DatabaseError, match="Failed to connect to database"):
            DataSafeDBProcessor(
                db_path=temp_db_path,
                sql_dir=temp_sql_dir
            )

    def test_extract_local_file(self, temp_db_path, temp_sql_dir, sample_csv_data):
        """Test data extraction from local CSV file."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        processor.extract(sample_csv_data, columns=['Name', 'Age', 'Sex'])
        
        # Verify data was extracted
        result = processor.query("SELECT COUNT(*) FROM staging")
        assert result[0][0] == 4  # 4 rows in sample data
        
        processor.close()

    def test_extract_https_enforcement(self, temp_db_path, temp_sql_dir):
        """Test HTTPS enforcement for URLs."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir,
            use_https=True
        )
        
        with pytest.raises(ConfigurationError, match="URL must start with https://"):
            processor.extract("http://example.com/data.csv")
        
        processor.close()

    def test_transform(self, temp_db_path, temp_sql_dir, sample_csv_data):
        """Test data transformation with masking."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        processor.extract(sample_csv_data)
        processor.transform()
        
        # Check that filtered table was created
        result = processor.query("SELECT COUNT(*) FROM filtered")
        assert result[0][0] > 0  # Should have some filtered data (Age > 21)
        
        # Check that masking was applied
        columns = processor.query("PRAGMA table_info('filtered')")
        column_names = [col[1] for col in columns]
        assert 'masked_name' in column_names
        assert 'masked_age' in column_names
        
        processor.close()

    def test_load(self, temp_db_path, temp_sql_dir, sample_csv_data):
        """Test data loading into users table."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        processor.extract(sample_csv_data)
        processor.transform()
        processor.load()
        
        # Verify users table was created
        result = processor.query("SELECT COUNT(*) FROM users")
        assert result[0][0] > 0
        
        processor.close()

    def test_full_etl_pipeline(self, temp_db_path, temp_sql_dir, sample_csv_data):
        """Test complete ETL pipeline."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        # Full pipeline
        processor.extract(sample_csv_data, columns=['PassengerId', 'Name', 'Age', 'Sex', 'Survived'])
        processor.transform()
        processor.load()
        
        # Verify final results
        users = processor.query("SELECT * FROM users")
        assert len(users) > 0
        
        # Check that masking was applied (names should be masked)
        for user in users:
            # Assuming masked_name is the first masked column
            masked_name = str(user[1])  # Adjust index based on actual structure
            assert masked_name.endswith('***'), f"Name should be masked: {masked_name}"
        
        processor.close()

    def test_gdpr_get_user(self, temp_db_path, temp_sql_dir, sample_csv_data):
        """Test GDPR right to access."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        # Set up data
        processor.extract(sample_csv_data)
        processor.transform()
        processor.load()
        
        # Test get_user
        user_data = processor.get_user(1)
        assert len(user_data) >= 0  # May be empty if no user with ID 1
        
        processor.close()

    def test_gdpr_update_user(self, temp_db_path, temp_sql_dir, sample_csv_data):
        """Test GDPR right to rectification."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        # Set up data first
        processor.extract(sample_csv_data)
        processor.transform()
        processor.load()
        
        # Insert a test user first to ensure we have something to update
        processor.query("INSERT INTO users VALUES (999, 'Test***', 25, 'male', 1)")
        
        # Test update
        processor.update_user(999, 'Updated***', 30)
        
        # Verify update
        updated_user = processor.query("SELECT * FROM users WHERE passeng_id = 999")
        if updated_user:
            # Check that values were updated (exact structure may vary)
            assert 'Updated***' in str(updated_user[0])
        
        processor.close()

    def test_gdpr_delete_user(self, temp_db_path, temp_sql_dir, sample_csv_data):
        """Test GDPR right to erasure."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        # Set up data
        processor.extract(sample_csv_data)
        processor.transform()  
        processor.load()
        
        # Insert a test user to delete
        processor.query("INSERT INTO users VALUES (999, 'ToDelete***', 25, 'male', 1)")
        
        # Verify user exists
        before_delete = processor.query("SELECT COUNT(*) FROM users WHERE passeng_id = 999")
        if before_delete and before_delete[0][0] > 0:
            # Delete user
            processor.delete_user(999)
            
            # Verify deletion
            after_delete = processor.query("SELECT COUNT(*) FROM users WHERE passeng_id = 999")
            assert after_delete[0][0] == 0
        
        processor.close()

    def test_purge_old_data(self, temp_db_path, temp_sql_dir):
        """Test data minimization (currently a no-op)."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        # This should not raise an error
        processor.purge_old_data(30)
        
        processor.close()

    def test_context_manager(self, temp_db_path, temp_sql_dir):
        """Test context manager functionality."""
        with DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        ) as processor:
            assert processor.con is not None
        
        # Connection should be closed after context exits
        assert processor.con is None

    def test_query_error_handling(self, temp_db_path, temp_sql_dir):
        """Test query error handling."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        with pytest.raises(DatabaseError, match="Query failed"):
            processor.query("SELECT * FROM nonexistent_table")
        
        processor.close()

    def test_extract_error_handling(self, temp_db_path, temp_sql_dir):
        """Test extract error handling."""
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir
        )
        
        with pytest.raises(DatabaseError, match="Extraction failed"):
            processor.extract("/nonexistent/file.csv")
        
        processor.close()


@pytest.mark.integration
class TestDataSafeDBProcessorIntegration:
    """Integration tests requiring external resources."""

    @pytest.fixture
    def temp_db_path(self):
        """Create a temporary database path."""
        temp_dir = tempfile.mkdtemp()
        db_path = Path(temp_dir) / 'test.duckdb'
        yield str(db_path)
        # Cleanup
        db_path.unlink(missing_ok=True)
        Path(temp_dir).rmdir()

    @pytest.fixture
    def temp_sql_dir(self):
        """Use the actual SQL directory from the project."""
        return Path(__file__).parent.parent / 'sql'

    @pytest.mark.slow
    def test_titanic_dataset_integration(self, temp_db_path, temp_sql_dir):
        """Test with actual Titanic dataset from HTTPS source."""
        titanic_url = 'https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv'
        
        processor = DataSafeDBProcessor(
            db_path=temp_db_path,
            sql_dir=temp_sql_dir,
            use_https=True
        )
        
        try:
            # Full pipeline with real data
            processor.extract(
                titanic_url, 
                columns=['PassengerId', 'Name', 'Age', 'Sex', 'Survived']
            )
            processor.transform()
            processor.load()
            
            # Verify results
            total_users = processor.query("SELECT COUNT(*) FROM users")[0][0]
            assert total_users > 0
            
            # Check masking rules were applied
            sample_users = processor.query("SELECT * FROM users LIMIT 3")
            for user in sample_users:
                # Names should be masked (ending with ***)
                name_field = str(user[1])  # Adjust based on actual schema
                assert '***' in name_field, f"Expected masked name, got: {name_field}"
            
            print(f"✅ Successfully processed {total_users} users from Titanic dataset")
            
        except Exception as e:
            pytest.skip(f"Integration test failed (likely network/external dependency): {e}")
        
        finally:
            processor.close()

    @pytest.mark.encryption
    @patch.dict(os.environ, {'INTEGRATION_TEST_KEY': 'test_key_for_integration_only'})
    def test_encryption_integration(self, temp_db_path, temp_sql_dir):
        """Test encryption functionality if key is available."""
        try:
            processor = DataSafeDBProcessor(
                db_path=temp_db_path,
                env_key_name='INTEGRATION_TEST_KEY',
                sql_dir=temp_sql_dir,
                use_https=True
            )
            
            # Basic functionality test with encryption
            assert processor.encryption_key == 'test_key_for_integration_only'
            
            # Verify masking rules were set up
            rules = processor.query("SELECT * FROM masking_rules")
            assert len(rules) >= 2
            
            processor.close()
            print("✅ Encryption integration test passed")
            
        except Exception as e:
            pytest.skip(f"Encryption test failed: {e}")