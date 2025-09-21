import requests
import sys
import json
from datetime import datetime

class MinecraftTeamAPITester:
    def __init__(self, base_url="https://minehub-team.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.user_token = None
        self.admin_token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.created_post_id = None
        self.created_request_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None, use_admin=False):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        # Add auth headers if needed
        if headers:
            test_headers.update(headers)
        elif use_admin and self.admin_token:
            test_headers['Authorization'] = f'Bearer {self.admin_token}'
        elif self.user_token:
            test_headers['Authorization'] = f'Bearer {self.user_token}'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    if isinstance(response_data, dict) and len(str(response_data)) < 200:
                        print(f"   Response: {response_data}")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {error_data}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_server_info(self):
        """Test server info endpoint"""
        success, response = self.run_test(
            "Server Info",
            "GET",
            "server-info",
            200
        )
        if success:
            expected_ip = "play.examplemcserver.com"
            if response.get('ip') == expected_ip:
                print(f"   ✅ Server IP correct: {expected_ip}")
            else:
                print(f"   ❌ Server IP incorrect: expected {expected_ip}, got {response.get('ip')}")
            
            rules = response.get('rules', [])
            if len(rules) >= 4:
                print(f"   ✅ Server rules present: {len(rules)} rules")
            else:
                print(f"   ❌ Server rules missing or incomplete")
        return success

    def test_user_registration(self):
        """Test user registration"""
        test_user = f"testuser_{datetime.now().strftime('%H%M%S')}"
        success, response = self.run_test(
            "User Registration",
            "POST",
            "auth/register",
            200,
            data={"username": test_user, "password": "TestPass123!"}
        )
        if success and response.get('username') == test_user:
            print(f"   ✅ User registered successfully: {test_user}")
            self.test_username = test_user
            self.test_password = "TestPass123!"
        return success

    def test_user_login(self):
        """Test user login"""
        success, response = self.run_test(
            "User Login",
            "POST",
            "auth/login",
            200,
            data={"username": self.test_username, "password": self.test_password}
        )
        if success and 'access_token' in response:
            self.user_token = response['access_token']
            print(f"   ✅ User logged in successfully")
            print(f"   User role: {response.get('user', {}).get('role', 'unknown')}")
        return success

    def test_admin_login(self):
        """Test admin login"""
        success, response = self.run_test(
            "Admin Login",
            "POST",
            "auth/login",
            200,
            data={"username": "admin", "password": "Minecraft123"}
        )
        if success and 'access_token' in response:
            self.admin_token = response['access_token']
            user_role = response.get('user', {}).get('role')
            if user_role == 'admin':
                print(f"   ✅ Admin logged in successfully with admin role")
            else:
                print(f"   ❌ Admin login successful but role is: {user_role}")
        return success

    def test_auth_me(self):
        """Test auth/me endpoint"""
        success, response = self.run_test(
            "Auth Me (User)",
            "GET",
            "auth/me",
            200
        )
        if success:
            print(f"   ✅ User info retrieved: {response.get('username')}")
        return success

    def test_forum_posts_get(self):
        """Test getting forum posts"""
        success, response = self.run_test(
            "Get Forum Posts",
            "GET",
            "forum/posts",
            200
        )
        if success:
            print(f"   ✅ Retrieved {len(response)} forum posts")
        return success

    def test_forum_post_create(self):
        """Test creating forum post"""
        success, response = self.run_test(
            "Create Forum Post",
            "POST",
            "forum/posts",
            200,
            data={
                "title": "Test Post from API",
                "content": "This is a test post created via API testing",
                "category": "general_discussion"
            }
        )
        if success and 'id' in response:
            self.created_post_id = response['id']
            print(f"   ✅ Forum post created with ID: {self.created_post_id}")
        return success

    def test_forum_post_replies(self):
        """Test forum post replies"""
        if not self.created_post_id:
            print("   ⚠️  Skipping reply test - no post ID available")
            return True
            
        # Test creating a reply
        success, response = self.run_test(
            "Create Forum Reply",
            "POST",
            f"forum/posts/{self.created_post_id}/replies",
            200,
            data={"content": "This is a test reply"}
        )
        if success:
            print(f"   ✅ Forum reply created")
            
            # Test getting replies
            success2, response2 = self.run_test(
                "Get Forum Replies",
                "GET",
                f"forum/posts/{self.created_post_id}/replies",
                200
            )
            if success2:
                print(f"   ✅ Retrieved {len(response2)} replies")
        return success

    def test_support_request_create(self):
        """Test creating support request"""
        success, response = self.run_test(
            "Create Support Request",
            "POST",
            "support/requests",
            200,
            data={
                "title": "Test Support Request",
                "content": "This is a test support request created via API testing"
            }
        )
        if success and 'id' in response:
            self.created_request_id = response['id']
            print(f"   ✅ Support request created with ID: {self.created_request_id}")
            if response.get('status') == 'pending':
                print(f"   ✅ Support request status is 'pending' as expected")
        return success

    def test_support_requests_get(self):
        """Test getting support requests"""
        # Test as regular user (should only see approved)
        success, response = self.run_test(
            "Get Support Requests (User)",
            "GET",
            "support/requests",
            200
        )
        if success:
            print(f"   ✅ User retrieved {len(response)} support requests")
            
        # Test as admin (should see all)
        success2, response2 = self.run_test(
            "Get Support Requests (Admin)",
            "GET",
            "support/requests?show_all=true",
            200,
            use_admin=True
        )
        if success2:
            print(f"   ✅ Admin retrieved {len(response2)} support requests")
            return success2
        return success

    def test_support_request_admin_update(self):
        """Test admin updating support request"""
        if not self.created_request_id:
            print("   ⚠️  Skipping admin update test - no request ID available")
            return True
            
        success, response = self.run_test(
            "Admin Update Support Request",
            "PUT",
            f"support/requests/{self.created_request_id}",
            200,
            data={
                "status": "approved",
                "admin_response": "Your request has been approved by admin"
            },
            use_admin=True
        )
        if success:
            if response.get('status') == 'approved':
                print(f"   ✅ Support request approved successfully")
            else:
                print(f"   ❌ Support request status not updated correctly")
        return success

def main():
    print("🚀 Starting Minecraft Team Website API Tests")
    print("=" * 60)
    
    tester = MinecraftTeamAPITester()
    
    # Test sequence
    tests = [
        ("Server Info", tester.test_server_info),
        ("User Registration", tester.test_user_registration),
        ("User Login", tester.test_user_login),
        ("Auth Me", tester.test_auth_me),
        ("Admin Login", tester.test_admin_login),
        ("Forum Posts Get", tester.test_forum_posts_get),
        ("Forum Post Create", tester.test_forum_post_create),
        ("Forum Post Replies", tester.test_forum_post_replies),
        ("Support Request Create", tester.test_support_request_create),
        ("Support Requests Get", tester.test_support_requests_get),
        ("Support Request Admin Update", tester.test_support_request_admin_update),
    ]
    
    failed_tests = []
    
    for test_name, test_func in tests:
        print(f"\n{'='*20} {test_name} {'='*20}")
        try:
            success = test_func()
            if not success:
                failed_tests.append(test_name)
        except Exception as e:
            print(f"❌ Test {test_name} failed with exception: {str(e)}")
            failed_tests.append(test_name)
    
    # Print final results
    print(f"\n{'='*60}")
    print(f"📊 FINAL RESULTS")
    print(f"{'='*60}")
    print(f"Tests passed: {tester.tests_passed}/{tester.tests_run}")
    print(f"Success rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    if failed_tests:
        print(f"\n❌ Failed tests:")
        for test in failed_tests:
            print(f"   - {test}")
        return 1
    else:
        print(f"\n✅ All tests passed!")
        return 0

if __name__ == "__main__":
    sys.exit(main())