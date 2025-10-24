import requests
import json

def search_github_bmw_profiles(per_page=30, max_pages=1):
    """
    Searches GitHub for user profiles mentioning 'BMW' in username, name, location, email, or bio.
    Fetches additional details like bio and company for each user to check for employment mentions.
    
    Args:
    - per_page (int): Number of results per page (max 100 for GitHub API).
    - max_pages (int): Maximum number of pages to fetch (to avoid rate limits).
    
    Returns:
    - List of dicts with user details.
    """
    base_url = "https://api.github.com"
    search_url = f"{base_url}/search/users"
    
    all_users = []
    headers = {'Accept': 'application/vnd.github.v3+json'}  # Optional: for better response handling
    
    for page in range(1, max_pages + 1):
        params = {
            'q': 'BMW',  # Search for 'BMW' in user profile fields
            'type': 'user',
            'per_page': per_page,
            'page': page
        }
        
        response = requests.get(search_url, params=params, headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            users = data.get('items', [])
            
            for user in users:
                # Fetch detailed user info
                user_detail_url = f"{base_url}/users/{user['login']}"
                user_response = requests.get(user_detail_url, headers=headers)
                
                if user_response.status_code == 200:
                    user_details = user_response.json()
                    # Handle None values for bio and company
                    bio = user_details.get('bio') or 'No bio available'
                    company = user_details.get('company') or 'No company listed'
                    
                    profile = {
                        'username': user_details.get('login', ''),
                        'name': user_details.get('name', ''),
                        'html_url': user_details.get('html_url', ''),
                        'bio': bio,
                        'company': company,
                        'location': user_details.get('location', 'No location'),
                        'email': user_details.get('email', 'No email')  # Often private
                    }
                    
                    # Simple filter: Check if BMW is mentioned in bio or company
                    if 'BMW' in bio.upper() or 'BMW' in company.upper():
                        all_users.append(profile)
                        print(json.dumps(profile, indent=2))  # Print for immediate output
                        print("-" * 50)
                else:
                    print(f"Failed to fetch details for {user['login']}: {user_response.status_code}")
            
            if not users:
                print(f"No more results on page {page}")
                break
        else:
            print(f"Search failed on page {page}: {response.status_code} - {response.text}")
            break
    
    return all_users

# Example usage
if __name__ == "__main__":
    profiles = search_github_bmw_profiles(per_page=10, max_pages=2)  # Start small to test
    print(f"\nFound {len(profiles)} profiles mentioning BMW in bio or company.")