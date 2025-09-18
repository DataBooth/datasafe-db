#!/usr/bin/env python3
"""
Security testing script for DataSafe DB.

This script tests the security validation system against various malicious inputs
to ensure SQL injection protection and safe template handling.
"""

from datasafe_db.security import create_security_validator, SecurityError


def test_sql_injection_attempts():
    """Test protection against SQL injection attacks."""
    print("🔒 Testing SQL Injection Protection")
    print("=" * 50)
    
    validator = create_security_validator(strict_mode=True)
    
    # Test cases: malicious inputs that should be blocked
    malicious_tests = [
        {
            "name": "SQL Injection in URL",
            "template": "SELECT * FROM {reader_func}('{dataset_url}')",
            "vars": {
                "reader_func": "read_csv",
                "dataset_url": "https://example.com/data.csv'; DROP TABLE users; --"
            }
        },
        {
            "name": "Function Injection",
            "template": "SELECT * FROM {reader_func}('{dataset_url}')",
            "vars": {
                "reader_func": "system('rm -rf /')",
                "dataset_url": "https://example.com/data.csv"
            }
        },
        {
            "name": "Column Injection",
            "template": "SELECT {columns} FROM read_csv('url')",
            "vars": {
                "columns": "name; DROP TABLE users; --"
            }
        },
        {
            "name": "HTTP URL (should fail HTTPS check)",
            "template": "SELECT * FROM read_csv('{dataset_url}')",
            "vars": {
                "dataset_url": "http://malicious-site.com/data.csv"
            }
        },
        {
            "name": "Untrusted Domain",
            "template": "SELECT * FROM read_csv('{dataset_url}')",
            "vars": {
                "dataset_url": "https://malicious-site.com/data.csv"
            }
        },
        {
            "name": "SQL Comments in Template",
            "template": "SELECT * FROM read_csv('url') -- DROP TABLE users",
            "vars": {}
        },
        {
            "name": "Union-based Injection",
            "template": "SELECT {columns} FROM read_csv('url')",
            "vars": {
                "columns": "name UNION SELECT password FROM admin_users"
            }
        }
    ]
    
    blocked_count = 0
    
    for test in malicious_tests:
        try:
            result = validator.validate_sql_template(test["template"], test["vars"])
            print(f"❌ SECURITY ISSUE: {test['name']} was NOT blocked!")
            print(f"   Result: {result}")
        except SecurityError as e:
            print(f"✅ {test['name']}: Blocked ({str(e)[:60]}...)")
            blocked_count += 1
        except Exception as e:
            print(f"⚠️  {test['name']}: Other error - {str(e)[:60]}...")
    
    print(f"\\n📊 Security Test Results: {blocked_count}/{len(malicious_tests)} attacks blocked")
    return blocked_count == len(malicious_tests)


def test_safe_inputs():
    """Test that legitimate inputs are allowed."""
    print("\\n✅ Testing Safe Inputs")
    print("=" * 30)
    
    validator = create_security_validator(strict_mode=False)  # Less strict for legitimate use
    
    safe_tests = [
        {
            "name": "Legitimate Titanic URL",
            "template": "SELECT {columns} FROM {reader_func}('{dataset_url}')",
            "vars": {
                "columns": "PassengerId, Name, Age",
                "reader_func": "read_csv",
                "dataset_url": "https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv"
            }
        },
        {
            "name": "Standard Column List",
            "template": "SELECT {columns} FROM staging",
            "vars": {
                "columns": "masked_name, masked_age, sex, survived"
            }
        },
        {
            "name": "Simple WHERE Clause",
            "template": "SELECT * FROM users WHERE age > {min_age}",
            "vars": {
                "min_age": "21"
            }
        }
    ]
    
    allowed_count = 0
    
    for test in safe_tests:
        try:
            result = validator.validate_sql_template(test["template"], test["vars"])
            print(f"✅ {test['name']}: Allowed")
            allowed_count += 1
        except SecurityError as e:
            print(f"❌ LEGITIMATE INPUT BLOCKED: {test['name']} - {e}")
        except Exception as e:
            print(f"⚠️  {test['name']}: Other error - {e}")
    
    print(f"\\n📊 Safe Input Results: {allowed_count}/{len(safe_tests)} legitimate inputs allowed")
    return allowed_count == len(safe_tests)


def test_parameterised_queries():
    """Test parameterised query validation."""
    print("\\n🔒 Testing Parameterised Query Protection")
    print("=" * 45)
    
    validator = create_security_validator()
    
    # Test safe parameterised queries
    safe_queries = [
        ("SELECT * FROM users WHERE id = ?", (123,)),
        ("UPDATE users SET name = ? WHERE id = ?", ("John", 456)),
        ("DELETE FROM users WHERE age > ?", (65,)),
    ]
    
    # Test dangerous parameterised queries
    dangerous_queries = [
        ("SELECT * FROM users WHERE id = ?; DROP TABLE users;", (123,)),
        ("SELECT * FROM users WHERE {column} = ?", (123,)),  # Template in param query
    ]
    
    safe_count = 0
    for sql, params in safe_queries:
        try:
            validator.validate_parameterised_query(sql, params)
            print(f"✅ Safe parameterised query allowed")
            safe_count += 1
        except SecurityError as e:
            print(f"❌ Safe query blocked: {e}")
    
    blocked_count = 0
    for sql, params in dangerous_queries:
        try:
            validator.validate_parameterised_query(sql, params)
            print(f"❌ SECURITY ISSUE: Dangerous parameterised query allowed!")
        except SecurityError:
            print(f"✅ Dangerous parameterised query blocked")
            blocked_count += 1
    
    print(f"\\n📊 Parameterised Query Results: {safe_count}/3 safe, {blocked_count}/2 dangerous blocked")
    return safe_count == 3 and blocked_count == 2


def main():
    """Run all security tests."""
    print("🛡️  DataSafe DB Security Testing")
    print("=" * 50)
    
    # Run tests
    injection_ok = test_sql_injection_attempts()
    safe_ok = test_safe_inputs() 
    param_ok = test_parameterised_queries()
    
    # Summary
    print("\\n" + "=" * 60)
    print("📋 SECURITY TEST SUMMARY")
    print("=" * 60)
    
    tests = [
        ("SQL Injection Protection", injection_ok),
        ("Safe Input Handling", safe_ok),
        ("Parameterised Queries", param_ok)
    ]
    
    passed = sum(1 for _, ok in tests if ok)
    
    for test_name, ok in tests:
        status = "✅ PASS" if ok else "❌ FAIL"
        print(f"{test_name:25} {status}")
    
    print(f"\\nOverall Security Score: {passed}/{len(tests)} tests passed")
    
    if passed == len(tests):
        print("\\n🎉 All security tests PASSED! The system is well protected.")
        return 0
    else:
        print("\\n⚠️  Some security tests FAILED! Review the implementation.")
        return 1


if __name__ == "__main__":
    exit(main())