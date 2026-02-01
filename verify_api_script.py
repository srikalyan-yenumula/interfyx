import httpx
import sys

BASE_URL = "http://localhost:8000"

def test_endpoint(method, path):
    try:
        url = f"{BASE_URL}{path}"
        print(f"Testing {method} {url}...")
        resp = httpx.request(method, url)
        print(f"Status: {resp.status_code}")
        if resp.status_code != 200:
            print(f"Response: {resp.text[:200]}")
        return resp.status_code
    except Exception as e:
        print(f"Connection failed: {e}")
        return 0

if __name__ == "__main__":
    print("--- API Health Check ---")
    test_endpoint("GET", "/health")
    test_endpoint("GET", "/api/experiences")
    test_endpoint("GET", "/api/experiences/") 
    test_endpoint("GET", "/feed")
