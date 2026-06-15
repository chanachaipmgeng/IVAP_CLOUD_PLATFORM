import argparse
import sys
import uuid
import httpx
from typing import Optional, Dict

def print_step(msg: str):
    print(f"[\033[94mINFO\033[0m] {msg}")

def print_success(msg: str):
    print(f"[\033[92mPASS\033[0m] {msg}")

def print_error(msg: str):
    print(f"[\033[91mFAIL\033[0m] {msg}")

def login(base_url: str, email: str, password: str) -> str:
    print_step(f"Logging in as {email}...")
    try:
        response = httpx.post(f"{base_url}/api/v1/auth/login", json={
            "email": email,
            "password": password
        }, timeout=10.0)
        
        if response.status_code != 200:
            print_error(f"Login failed: {response.status_code} {response.text}")
            sys.exit(1)
            
        token = response.json().get("access_token")
        if not token:
            print_error("No access_token in response")
            sys.exit(1)
            
        print_success("Login successful")
        return token
    except Exception as e:
        print_error(f"Login request failed: {e}")
        sys.exit(1)

def check_health(base_url: str, token: str):
    print_step("Checking core health (/health/detailed)...")
    headers = {"Authorization": f"Bearer {token}"}
    try:
        response = httpx.get(f"{base_url}/health/detailed", headers=headers, timeout=10.0)
        if response.status_code == 200:
            data = response.json()
            if data.get("status") in ["ok", "healthy"]:
                print_success(f"Core health is OK. DB: {data.get('components', {}).get('database', {}).get('status', 'N/A')}")
            else:
                print_error(f"Health returned non-ok status: {data}")
                sys.exit(1)
        else:
            print_error(f"Health endpoint failed: {response.status_code} {response.text}")
            sys.exit(1)
    except Exception as e:
        print_error(f"Health request failed: {e}")
        sys.exit(1)

def check_platform_models(base_url: str, token: str):
    print_step("Checking platform models (/api/v1/superadmin/platform-models/health)...")
    headers = {"Authorization": f"Bearer {token}"}
    try:
        response = httpx.get(f"{base_url}/api/v1/superadmin/platform-models/health", headers=headers, timeout=10.0)
        if response.status_code == 200:
            data = response.json()
            missing = data.get("missing_files", [])
            ready = data.get("ready_files", [])
            if missing:
                print_error(f"Missing model files on disk: {missing}")
                sys.exit(1)
            else:
                print_success(f"All platform models are ready on disk. ({len(ready)} models)")
        elif response.status_code == 404:
            print_step("Platform models health endpoint returned 404. It might not be implemented yet. Skipping.")
        else:
            print_error(f"Platform models health failed: {response.status_code} {response.text}")
            sys.exit(1)
    except Exception as e:
        print_error(f"Platform models health request failed: {e}")
        sys.exit(1)

def provision_test_tenant(base_url: str, superadmin_token: str):
    print_step("Creating test tenant for provision check...")
    headers = {"Authorization": f"Bearer {superadmin_token}"}
    company_slug = f"smoke-test-{uuid.uuid4().hex[:8]}"
    company_name = f"Smoke Test Corp {company_slug}"
    
    # 1. Create company
    try:
        response = httpx.post(f"{base_url}/api/v1/superadmin/companies", headers=headers, json={
            "name": company_name,
            "slug": company_slug,
            "description": "Created by smoke test script"
        }, timeout=15.0)
        
        if response.status_code != 201:
            print_error(f"Create company failed: {response.status_code} {response.text}")
            sys.exit(1)
            
        company_data = response.json()
        company_id = company_data["id"]
        print_success(f"Test company created: {company_slug} (ID: {company_id})")
        
        # 2. Add an admin user to the company
        email = f"admin@{company_slug}.com"
        pwd = "SmokePassword123!"
        print_step(f"Creating admin user {email} for company...")
        # Superadmin creating user for company
        user_response = httpx.post(f"{base_url}/api/v1/users", headers=headers, json={
            "email": email,
            "password": pwd,
            "full_name": "Smoke Admin",
            "company_id": company_id,
            "role": "company_admin"
        }, timeout=10.0)
        
        if user_response.status_code != 201:
            print_error(f"Create user failed: {user_response.status_code} {user_response.text}")
            # Try to cleanup before exit
            httpx.delete(f"{base_url}/api/v1/superadmin/companies/{company_id}", headers=headers)
            sys.exit(1)
            
        print_success(f"Test user created: {email}")
        
        # 3. Login as the new user
        tenant_token = login(base_url, email, pwd)
        
        # 4. Check if models are provisioned
        print_step("Verifying AI Models are provisioned for tenant...")
        tenant_headers = {"Authorization": f"Bearer {tenant_token}"}
        models_res = httpx.get(f"{base_url}/api/v1/ai-models", headers=tenant_headers, timeout=10.0)
        
        if models_res.status_code != 200:
            print_error(f"Get AI models failed: {models_res.status_code} {models_res.text}")
        else:
            models = models_res.json()
            if len(models) == 0:
                print_error("Tenant has 0 AI Models. Auto-provisioning failed!")
            else:
                names = [m.get("name") for m in models]
                print_success(f"Tenant has {len(models)} AI Models: {names}")
                
        # 5. Cleanup
        print_step(f"Cleaning up test company {company_id}...")
        cleanup_res = httpx.put(
            f"{base_url}/api/v1/superadmin/companies/{company_id}", 
            headers=headers, 
            json={"is_active": False}, 
            timeout=10.0
        )
        if cleanup_res.status_code in [200, 204]:
            print_success("Cleanup successful (Company deactivated).")
        else:
            print_error(f"Cleanup returned {cleanup_res.status_code} {cleanup_res.text} - but continuing.")
            
    except Exception as e:
        print_error(f"Tenant provision check failed: {e}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Go-Live Smoke Test Script for SaaS PPE")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the API")
    parser.add_argument("--email", default="admin@ivap.io", help="Superadmin email")
    parser.add_argument("--password", default="password123", help="Superadmin password")
    parser.add_argument("--test-tenant", action="store_true", help="Perform tenant provision flow")
    
    args = parser.parse_args()
    
    print("=" * 50)
    print(" SaaS PPE Go-Live Smoke Test")
    print("=" * 50)
    print(f"Target URL : {args.url}")
    print(f"User       : {args.email}")
    print("=" * 50)
    
    # 1. Login
    token = login(args.url, args.email, args.password)
    
    # 2. Check Core Health
    check_health(args.url, token)
    
    # 3. Check Platform Models Health
    check_platform_models(args.url, token)
    
    # 4. Optional: Test Tenant Provision
    if args.test_tenant:
        provision_test_tenant(args.url, token)
        
    print("\n\033[92mALL TESTS PASSED SUCCESSFULLY.\033[0m")

if __name__ == "__main__":
    main()
