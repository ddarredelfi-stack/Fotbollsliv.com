#!/usr/bin/env python3
"""
External API Testing Script
Testing endpoints from https://skytteliga-stats-1.preview.emergentagent.com/api
"""

import requests
import json
from typing import Dict, Any

BASE_URL = "https://skytteliga-stats-1.preview.emergentagent.com/api"

def test_api_endpoint(method: str, endpoint: str, data: Dict[Any, Any] = None, params: Dict[str, Any] = None):
    """Test an API endpoint and return detailed results"""
    url = f"{BASE_URL}{endpoint}"
    
    print(f"\n{'='*60}")
    print(f"Testing: {method} {url}")
    if params:
        print(f"Params: {params}")
    if data:
        print(f"Data: {json.dumps(data, indent=2)}")
    print(f"{'='*60}")
    
    try:
        if method.upper() == 'GET':
            response = requests.get(url, params=params, timeout=10)
        elif method.upper() == 'POST':
            response = requests.post(url, json=data, params=params, timeout=10)
        else:
            print(f"❌ Unsupported method: {method}")
            return False
            
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        # Try to parse JSON response
        try:
            response_data = response.json()
            print(f"Response Data: {json.dumps(response_data, indent=2)}")
        except json.JSONDecodeError:
            print(f"Response Text: {response.text}")
        
        # Check if response is successful
        if 200 <= response.status_code < 300:
            print("✅ SUCCESS")
            return True
        else:
            print(f"❌ FAILED - Status code: {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ REQUEST ERROR: {str(e)}")
        return False

def main():
    """Test all external API endpoints"""
    
    print("Starting External API Testing")
    print(f"Base URL: {BASE_URL}")
    
    results = {}
    
    # 1. Test Marathon Table endpoint
    print("\n" + "="*80)
    print("1. TESTING MARATHON TABLE ENDPOINT")
    print("="*80)
    
    # Test basic marathon table
    results['marathon_table_basic'] = test_api_endpoint('GET', '/marathon-table')
    
    # Test marathon table with pagination
    results['marathon_table_pagination'] = test_api_endpoint('GET', '/marathon-table', 
                                                           params={'page': 1, 'limit': 10})
    
    # Test marathon table with different parameters
    results['marathon_table_params'] = test_api_endpoint('GET', '/marathon-table', 
                                                       params={'division': 1, 'season': 2024})
    
    # 2. Test Top Scorers endpoint
    print("\n" + "="*80)
    print("2. TESTING TOP SCORERS ENDPOINT")
    print("="*80)
    
    results['top_scorers_basic'] = test_api_endpoint('GET', '/top-scorers')
    
    # Test with pagination
    results['top_scorers_pagination'] = test_api_endpoint('GET', '/top-scorers', 
                                                        params={'page': 1, 'limit': 10})
    
    # Test with division filter
    results['top_scorers_division'] = test_api_endpoint('GET', '/top-scorers', 
                                                      params={'division': 1})
    
    # 3. Test Ads endpoint
    print("\n" + "="*80)
    print("3. TESTING ADS ENDPOINT")
    print("="*80)
    
    results['ads_basic'] = test_api_endpoint('GET', '/ads')
    
    # 4. Test Auth Login endpoint
    print("\n" + "="*80)
    print("4. TESTING AUTH LOGIN ENDPOINT")
    print("="*80)
    
    # Test with sample credentials
    login_data = {
        "email": "test@example.com",
        "password": "testpassword123"
    }
    results['auth_login'] = test_api_endpoint('POST', '/auth/login', data=login_data)
    
    # Test with invalid credentials
    invalid_login_data = {
        "email": "invalid@example.com", 
        "password": "wrongpassword"
    }
    results['auth_login_invalid'] = test_api_endpoint('POST', '/auth/login', data=invalid_login_data)
    
    # Test with missing fields
    incomplete_login_data = {
        "email": "test@example.com"
        # Missing password
    }
    results['auth_login_incomplete'] = test_api_endpoint('POST', '/auth/login', data=incomplete_login_data)
    
    # 5. Test Auth Register endpoint
    print("\n" + "="*80)
    print("5. TESTING AUTH REGISTER ENDPOINT")
    print("="*80)
    
    # Test with sample registration data
    register_data = {
        "email": "newuser@example.com",
        "password": "newpassword123",
        "name": "Test User"
    }
    results['auth_register'] = test_api_endpoint('POST', '/auth/register', data=register_data)
    
    # Test with existing email (should fail)
    existing_user_data = {
        "email": "test@example.com",  # Assuming this might exist
        "password": "password123",
        "name": "Existing User"
    }
    results['auth_register_existing'] = test_api_endpoint('POST', '/auth/register', data=existing_user_data)
    
    # Test with invalid data
    invalid_register_data = {
        "email": "invalid-email",  # Invalid email format
        "password": "123",  # Too short
        "name": ""  # Empty name
    }
    results['auth_register_invalid'] = test_api_endpoint('POST', '/auth/register', data=invalid_register_data)
    
    # Summary
    print("\n" + "="*80)
    print("TESTING SUMMARY")
    print("="*80)
    
    successful_tests = []
    failed_tests = []
    
    for test_name, success in results.items():
        if success:
            successful_tests.append(test_name)
            print(f"✅ {test_name}")
        else:
            failed_tests.append(test_name)
            print(f"❌ {test_name}")
    
    print(f"\nTotal Tests: {len(results)}")
    print(f"Successful: {len(successful_tests)}")
    print(f"Failed: {len(failed_tests)}")
    
    if failed_tests:
        print(f"\nFailed Tests: {', '.join(failed_tests)}")
        return False
    else:
        print("\n🎉 All tests passed!")
        return True

if __name__ == "__main__":
    main()