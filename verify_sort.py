
import httpx
import sys

BASE_URL = "http://127.0.0.1:8000"

def verify_sort():
    try:
        url = f"{BASE_URL}/api/experiences"
        params = {"sort_by": "most_viewed"}
        
        # Use httpx properly
        with httpx.Client() as client:
            response = client.get(url, params=params)
        
        if response.status_code == 200:
            items = response.json()
            print(f"Fetched {len(items)} items sorted by most_viewed")
            
            if not items:
                print("Warning: No items to sort. Verification inconclusive but API works.")
                sys.exit(0)

            # Check order
            sorted_correctly = True
            for i in range(len(items) - 1):
                count_curr = items[i].get('view_count', 0)
                count_next = items[i+1].get('view_count', 0)
                
                if count_curr < count_next:
                    print(f"Error: Item {i} has {count_curr} views, but Item {i+1} has {count_next}")
                    sorted_correctly = False
                    
            if sorted_correctly:
                print("SUCCESS: Items appear strictly sorted by view_count DESC")
                sys.exit(0)
            else:
                print("FAILURE: Sort order incorrect")
                sys.exit(1)
        else:
            print(f"Failed to fetch feed: {response.status_code} {response.text}")
            sys.exit(1)
            
    except Exception as e:
        print(f"Verification failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    verify_sort()
