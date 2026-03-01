#!/usr/bin/env python3
"""
Swedish Football Statistics API Testing Script
Testing specific endpoints from the review request for https://skytteliga-stats-1.preview.emergentagent.com
"""

import requests
import json
from typing import Dict, Any, List

BASE_URL = "https://skytteliga-stats-1.preview.emergentagent.com"

def test_api_endpoint(method: str, endpoint: str, expected_status: int = 200, data: Dict[Any, Any] = None, params: Dict[str, Any] = None):
    """Test an API endpoint and return detailed results"""
    url = f"{BASE_URL}{endpoint}"
    
    print(f"\n{'='*80}")
    print(f"Testing: {method} {url}")
    if params:
        print(f"Params: {params}")
    if data:
        print(f"Data: {json.dumps(data, indent=2)}")
    print(f"Expected Status: {expected_status}")
    print(f"{'='*80}")
    
    try:
        if method.upper() == 'GET':
            response = requests.get(url, params=params, timeout=15)
        elif method.upper() == 'POST':
            response = requests.post(url, json=data, params=params, timeout=15)
        else:
            print(f"❌ Unsupported method: {method}")
            return False, None
            
        print(f"Status Code: {response.status_code}")
        
        # Try to parse JSON response
        response_data = None
        try:
            response_data = response.json()
            print(f"Response Data: {json.dumps(response_data, indent=2)}")
        except json.JSONDecodeError:
            print(f"Response Text: {response.text}")
        
        # Check if response status matches expected
        if response.status_code == expected_status:
            print("✅ SUCCESS")
            return True, response_data
        else:
            print(f"❌ FAILED - Expected status: {expected_status}, Got: {response.status_code}")
            return False, response_data
            
    except requests.exceptions.RequestException as e:
        print(f"❌ REQUEST ERROR: {str(e)}")
        return False, None

def validate_marathon_table_structure(data):
    """Validate marathon table response structure"""
    if not isinstance(data, dict):
        return False, "Response is not a dictionary"
    
    # Check if it has teams data or similar structure
    if 'data' in data or 'teams' in data or isinstance(data, list):
        return True, "Valid structure"
    elif 'error' in data:
        return False, f"API returned error: {data['error']}"
    
    return True, "Response received"

def validate_top_scorers_structure(data):
    """Validate top scorers response structure"""
    if not isinstance(data, dict):
        return False, "Response is not a dictionary"
    
    # Check for data structure or empty result for 2026
    if 'data' in data or 'players' in data or 'scorers' in data:
        return True, "Valid structure"
    elif isinstance(data, list) and len(data) == 0:
        return True, "Empty list (valid for new season)"
    elif 'error' in data:
        return False, f"API returned error: {data['error']}"
    
    return True, "Response received"

def main():
    """Test all API endpoints from the review request"""
    
    print("Starting Swedish Football Statistics API Testing")
    print(f"Base URL: {BASE_URL}")
    
    results = {}
    
    # 1. Test GET /api/ - Should return API info
    print("\n" + "="*100)
    print("1. TESTING GET /api/ - API INFO")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/')
    results['api_info'] = success
    if success and data:
        print("API Info validation: ✅ Retrieved successfully")
    
    # 2. Test GET /api/marathon-table?season=2025 - Should return team data for 2025 season
    print("\n" + "="*100)
    print("2. TESTING GET /api/marathon-table?season=2025 - 2025 SEASON DATA")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/marathon-table', params={'season': 2025})
    results['marathon_table_2025'] = success
    if success and data:
        is_valid, msg = validate_marathon_table_structure(data)
        print(f"Data validation: {'✅' if is_valid else '❌'} {msg}")
    
    # 3. Test GET /api/marathon-table?season=2026 - Should return team data for 2026 season (new season, 0 matches played)
    print("\n" + "="*100)
    print("3. TESTING GET /api/marathon-table?season=2026 - 2026 SEASON DATA (NEW SEASON)")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/marathon-table', params={'season': 2026})
    results['marathon_table_2026'] = success
    if success and data:
        is_valid, msg = validate_marathon_table_structure(data)
        print(f"Data validation: {'✅' if is_valid else '❌'} {msg}")
        # Check if teams have 0 matches played for new season
        if isinstance(data, dict) and 'data' in data:
            teams = data['data']
            if isinstance(teams, list) and len(teams) > 0:
                first_team = teams[0]
                if 'matches' in first_team or 'games_played' in first_team or 'S' in first_team:
                    matches_key = 'matches' if 'matches' in first_team else ('games_played' if 'games_played' in first_team else 'S')
                    print(f"New season check: Team matches = {first_team.get(matches_key, 'N/A')}")
    
    # 4. Test GET /api/marathon-table?season=2025&division=Allsvenskan - Should filter by division
    print("\n" + "="*100)
    print("4. TESTING GET /api/marathon-table?season=2025&division=Allsvenskan - DIVISION FILTER")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/marathon-table', params={'season': 2025, 'division': 'Allsvenskan'})
    results['marathon_table_division'] = success
    if success and data:
        is_valid, msg = validate_marathon_table_structure(data)
        print(f"Division filter validation: {'✅' if is_valid else '❌'} {msg}")
    
    # 5. Test GET /api/top-scorers?season=2025 - Should return player scoring data
    print("\n" + "="*100)
    print("5. TESTING GET /api/top-scorers?season=2025 - PLAYER SCORING DATA")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/top-scorers', params={'season': 2025})
    results['top_scorers_2025'] = success
    if success and data:
        is_valid, msg = validate_top_scorers_structure(data)
        print(f"Scoring data validation: {'✅' if is_valid else '❌'} {msg}")
    
    # 6. Test GET /api/top-scorers?season=2026 - Should return empty player list (season not started)
    print("\n" + "="*100)
    print("6. TESTING GET /api/top-scorers?season=2026 - EMPTY PLAYER LIST (NEW SEASON)")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/top-scorers', params={'season': 2026})
    results['top_scorers_2026'] = success
    if success and data:
        is_valid, msg = validate_top_scorers_structure(data)
        print(f"Empty season validation: {'✅' if is_valid else '❌'} {msg}")
        # Check if it's empty or has minimal data for new season
        if isinstance(data, dict):
            if 'data' in data and isinstance(data['data'], list):
                print(f"Players count for 2026: {len(data['data'])}")
            elif isinstance(data, list):
                print(f"Players count for 2026: {len(data)}")
    
    # 7. Test GET /api/ads - Should return active advertisements (Vampli ad)
    print("\n" + "="*100)
    print("7. TESTING GET /api/ads - ACTIVE ADVERTISEMENTS")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/ads')
    results['ads'] = success
    if success and data:
        print("Ads validation: ✅ Retrieved successfully")
        if isinstance(data, dict) and 'ads' in data:
            ads = data['ads']
            print(f"Number of ads: {len(ads) if isinstance(ads, list) else 'Not a list'}")
        elif isinstance(data, list):
            print(f"Number of ads: {len(data)}")
    
    # 8. Test GET /api/seasons - Should return available seasons including 2026
    print("\n" + "="*100)
    print("8. TESTING GET /api/seasons - AVAILABLE SEASONS (INCLUDING 2026)")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/seasons')
    results['seasons'] = success
    if success and data:
        print("Seasons validation: ✅ Retrieved successfully")
        # Check if 2026 is included
        seasons_list = []
        if isinstance(data, dict) and 'seasons' in data:
            seasons_list = data['seasons']
        elif isinstance(data, list):
            seasons_list = data
        
        if seasons_list:
            print(f"Available seasons: {seasons_list}")
            if 2026 in seasons_list or '2026' in seasons_list:
                print("✅ 2026 season found in available seasons")
            else:
                print("❌ 2026 season NOT found in available seasons")
    
    # 9. Test GET /api/teams-list?season=2025 - Should return list of team names
    print("\n" + "="*100)
    print("9. TESTING GET /api/teams-list?season=2025 - TEAM NAMES LIST")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/teams-list', params={'season': 2025})
    results['teams_list'] = success
    if success and data:
        print("Teams list validation: ✅ Retrieved successfully")
        if isinstance(data, dict) and 'teams' in data:
            teams = data['teams']
            print(f"Number of teams: {len(teams) if isinstance(teams, list) else 'Not a list'}")
        elif isinstance(data, list):
            print(f"Number of teams: {len(data)}")
    
    # 10. Test GET /api/compare-teams?team1=Hammarby+IF&team2=AIK&season=2025 - Should return comparison of two teams
    print("\n" + "="*100)
    print("10. TESTING GET /api/compare-teams - VALID TEAM COMPARISON")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/compare-teams', 
                                    params={'team1': 'Hammarby IF', 'team2': 'AIK', 'season': 2025})
    results['compare_teams_valid'] = success
    if success and data:
        print("Team comparison validation: ✅ Retrieved successfully")
    
    # 11. Test GET /api/compare-teams?team1=InvalidTeam&team2=AIK&season=2025 - Should return 404 error
    print("\n" + "="*100)
    print("11. TESTING GET /api/compare-teams - INVALID TEAM (SHOULD RETURN 404)")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/compare-teams', expected_status=404,
                                    params={'team1': 'InvalidTeam', 'team2': 'AIK', 'season': 2025})
    results['compare_teams_invalid'] = success
    if success:
        print("Invalid team validation: ✅ Correctly returned 404 error")
    
    # 12. Test GET /api/stats?season=2025 - Should return overall statistics
    print("\n" + "="*100)
    print("12. TESTING GET /api/stats?season=2025 - OVERALL STATISTICS")
    print("="*100)
    
    success, data = test_api_endpoint('GET', '/api/stats', params={'season': 2025})
    results['stats'] = success
    if success and data:
        print("Stats validation: ✅ Retrieved successfully")
    
    # Summary
    print("\n" + "="*100)
    print("TESTING SUMMARY")
    print("="*100)
    
    successful_tests = []
    failed_tests = []
    
    test_descriptions = {
        'api_info': '1. GET /api/ - API Info',
        'marathon_table_2025': '2. GET /api/marathon-table?season=2025 - 2025 Season Data',
        'marathon_table_2026': '3. GET /api/marathon-table?season=2026 - 2026 Season Data (New)',
        'marathon_table_division': '4. GET /api/marathon-table with division filter',
        'top_scorers_2025': '5. GET /api/top-scorers?season=2025 - Player Scoring Data',
        'top_scorers_2026': '6. GET /api/top-scorers?season=2026 - Empty Player List',
        'ads': '7. GET /api/ads - Active Advertisements',
        'seasons': '8. GET /api/seasons - Available Seasons',
        'teams_list': '9. GET /api/teams-list?season=2025 - Team Names List',
        'compare_teams_valid': '10. GET /api/compare-teams - Valid Team Comparison',
        'compare_teams_invalid': '11. GET /api/compare-teams - Invalid Team (404 Expected)',
        'stats': '12. GET /api/stats?season=2025 - Overall Statistics'
    }
    
    for test_name, success in results.items():
        description = test_descriptions.get(test_name, test_name)
        if success:
            successful_tests.append(test_name)
            print(f"✅ {description}")
        else:
            failed_tests.append(test_name)
            print(f"❌ {description}")
    
    print(f"\nTotal Tests: {len(results)}")
    print(f"Successful: {len(successful_tests)}")
    print(f"Failed: {len(failed_tests)}")
    
    if failed_tests:
        print(f"\nFailed Tests:")
        for test_name in failed_tests:
            print(f"  - {test_descriptions.get(test_name, test_name)}")
        return False
    else:
        print("\n🎉 All tests passed!")
        return True

if __name__ == "__main__":
    main()