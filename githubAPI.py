import requests
import json
import os
import time
from datetime import datetime
from typing import List, Dict, Any
import re
from pathlib import Path
from dotenv import load_dotenv
from src.commit_skills import analyze_user_skills

# Liste der ausgeschlossenen GitHub-Profile
EXCLUDED_PROFILES = {
    'BayerischeMotorenWerke'
}

def is_excluded_profile(username: str) -> bool:
    """
    Überprüft, ob ein Benutzername zu den ausgeschlossenen Profilen gehört.
    
    Args:
    - username (str): Der zu überprüfende GitHub-Benutzername
    
    Returns:
    - bool: True wenn der Benutzer ausgeschlossen werden soll
    """
    username = username.lower()
    return any(bot in username for bot in EXCLUDED_PROFILES) or username in EXCLUDED_PROFILES

# Load environment variables from .env file
env_path = Path(__file__).resolve().parent / '.env'
load_dotenv(env_path)

def is_likely_bmw_employee(bio: str, company: str, location: str) -> bool:
    """
    Checks if a profile is likely to belong to a BMW employee based on various indicators.
    
    Args:
    - bio (str): User's bio text
    - company (str): User's company information
    - location (str): User's location
    
    Returns:
    - bool: True if profile likely belongs to a BMW employee
    """
    # Convert all inputs to uppercase for case-insensitive matching
    bio = (bio or '').upper()
    company = (company or '').upper()
    location = (location or '').upper()
    
    # BMW variations and related terms
    bmw_terms = [
        'BMW', 'BMW GROUP', 'BMW AG', 'BAYERISCHE MOTOREN WERKE',
        'BMW MOTORRAD', 'BMW I', 'BMW M'
    ]
    
    # BMW locations
    bmw_locations = [
        'MUNICH', 'MÜNCHEN', 'MUENCHEN',  # HQ
        'DINGOLFING', 'REGENSBURG', 'LEIPZIG',  # Major plants
        'SPARTANBURG', 'SOUTH CAROLINA',  # US manufacturing
        'OXFORD', 'GOODWOOD',  # UK
        'SHENYANG', 'DADONG', 'TIEXI'  # China
    ]
    
    # Check for BMW mentions in company field
    is_bmw_company = any(term in company for term in bmw_terms)
    
    # Check for BMW locations
    is_bmw_location = any(loc in location for loc in bmw_locations)
    
    # Check bio for specific BMW-related terms
    bmw_role_indicators = [
        'BMW', 'AUTOMOTIVE', 'DEVELOPER', 'ENGINEER', 'DESIGNER',
        'SOFTWARE', 'MANAGER', 'PROJEKTLEITER', 'ENTWICKLER'
    ]
    has_bmw_role = any(indicator in bio for indicator in bmw_role_indicators)
    
    # Scoring system
    score = 0
    if is_bmw_company:
        score += 3
    if is_bmw_location:
        score += 2
    if has_bmw_role:
        score += 1

    return score >= 3  # Require at least 3 points for high confidence

def search_github_bmw_profiles(per_page: int = 30, max_pages: int = 3, pdf_text: str = "", skills_keywords=None, weights=None) -> List[Dict[str, Any]]:
    """
    Searches GitHub for profiles likely belonging to BMW employees.
    
    Args:
    - per_page (int): Number of results per page (max 100 for GitHub API)
    - max_pages (int): Maximum number of pages to fetch
    
    Returns:
    - List of dicts with user details (only those with confidence > 3)
    """
    base_url = "https://api.github.com"
    search_url = f"{base_url}/search/users"
    
    # Extended search queries for better coverage. These terms try to hit
    # username, name, bio, company and location matches. We include multiple
    # variants and role keywords to broaden recall.
    search_queries = [
        'BMW',
        'bmwgroup',
    ]
    
    all_users = []
    seen_usernames = set()  # Track unique users

    # Load configuration from environment
    max_profiles_returned = int(os.getenv('MAX_PROFILES_RETURNED', '200'))
    max_candidates_to_inspect = int(os.getenv('MAX_CANDIDATES_INSPECT', '500'))
    inspected_candidates = 0

    # Configure request headers
    headers = {
        'Accept': 'application/vnd.github.v3+json',
        'User-Agent': 'BMW-Profile-Analyzer'
    }
    
    # Load GitHub token from environment
    token = os.getenv('GITHUB_TOKEN')
    if token:
        headers['Authorization'] = f'token {token}'
        print("✓ Using GitHub token from .env")
    else:
        print("⚠️ No GITHUB_TOKEN found in .env file - rate limits will be lower")

    # --- Strategy A: discover BMW-related organizations first and collect their public members ---
    def discover_org_members(org_queries: List[str], max_orgs: int = 10) -> List[str]:
        org_members = []
        found_orgs = []
        for oq in org_queries:
            try:
                resp = requests.get(search_url, params={'q': oq, 'type': 'org', 'per_page': 10}, headers=headers)
                resp.raise_for_status()
                items = resp.json().get('items', [])
                for it in items:
                    login = it.get('login')
                    if login and login not in found_orgs:
                        found_orgs.append(login)
                        if len(found_orgs) >= max_orgs:
                            break
                if len(found_orgs) >= max_orgs:
                    break
            except Exception:
                continue

        # For each org, fetch public members (fast path) and add to candidates
        for org in found_orgs:
            try:
                members_url = f"{base_url}/orgs/{org}/members"
                mres = requests.get(members_url, params={'per_page': 100}, headers=headers)
                if mres.status_code == 200:
                    for m in mres.json():
                        login = m.get('login')
                        if login and login not in seen_usernames:
                            org_members.append(login)
                            seen_usernames.add(login)
                # be polite
                time.sleep(0.5)
            except Exception:
                continue

        return org_members

    org_queries = ['BMW org', 'BMWGroup', 'BMWgroup', 'BMW-Motorrad', 'BMW-Engineering']
    org_candidates = discover_org_members(org_queries, max_orgs=8)
    if org_candidates:
        print(f"Discovered {len(org_candidates)} candidate members from BMW-related orgs (fast path)")

    # Merge org_candidates into initial candidate queue by creating a small synthetic query list
    # We'll inspect org member logins first before running broad searches.
    priority_user_logins = list(org_candidates)

    # Now iterate priority logins first
    for username in priority_user_logins:
        if len(all_users) >= max_profiles_returned:
            break
        inspected_candidates += 1
        # Fetch detailed user info
        user_detail_url = f"{base_url}/users/{username}"
        try:
            ures = requests.get(user_detail_url, headers=headers)
            if ures.status_code != 200:
                continue
            d = ures.json()
        except Exception:
            continue
        # Skip organizations but log it
        if d.get('type', '').lower() == 'organization':
            print(f"Skipping organization account: {username}")
            continue

        bio = d.get('bio') or ''
        company = d.get('company') or ''
        location = d.get('location') or ''

        # Create profile with confidence score
        confidence = 0
        if is_likely_bmw_employee(bio, company, location):
            confidence += 3
        if any('BMW' in o.upper() for o in (d.get('organizations') or [])):
            confidence += 2
            
        # --- MODIFICATION 1 ---
        # Only add profiles if confidence score is greater than 3
        if confidence >= 3:
            profile = {
                'username': username,
                'name': d.get('name', ''),
                'html_url': d.get('html_url', ''),
                'bio': bio,
                'company': company,
                'location': location,
                'email': d.get('email', ''),
                'public_repos': d.get('public_repos', 0),
                'followers': d.get('followers', 0),
                'confidence_score': confidence
            }
            
            all_users.append(profile)
            print(f"Found high-confidence BMW profile: {username} (confidence: {confidence})")
        # --- END MODIFICATION 1 ---

    # If we already collected enough from orgs, return early
    if len(all_users) >= max_profiles_returned:
        return all_users

    # --- Strategy B: broad user searches (limited inspection) ---
    for query in search_queries:
        print(f"\nSearching with query: {query}")
        
        for page in range(1, max_pages + 1):
            params = {
                'q': query,
                'type': 'user',
                'per_page': per_page,
                'page': page
            }
            
            try:
                response = requests.get(search_url, params=params, headers=headers)
                response.raise_for_status()
                
                data = response.json()
                users = data.get('items', [])
            
                for user in users:
                    # Skip organization accounts
                    if user.get('type', '').lower() == 'organization':
                        continue

                    username = user['login']
                    if username in seen_usernames:
                        continue

                    # limit how many candidates we inspect to keep runtime bounded
                    if inspected_candidates >= max_candidates_to_inspect:
                        break
                    inspected_candidates += 1

                    seen_usernames.add(username)

                    # Fetch detailed user info
                    user_detail_url = f"{base_url}/users/{username}"
                    user_response = requests.get(user_detail_url, headers=headers)
                    if user_response.status_code != 200:
                        continue
                    user_details = user_response.json()
                    bio = user_details.get('bio') or ''
                    company = user_details.get('company') or ''
                    location = user_details.get('location') or ''

                    # Calculate confidence score
                    confidence = 0
                    if is_likely_bmw_employee(bio, company, location):
                        confidence += 3
                    if 'BMW' in (user_details.get('login', '') + ' ' + (user_details.get('name') or '')).upper():
                        confidence += 1

                    # fetch lightweight org info
                    orgs = []
                    try:
                        orgs_url = f"{base_url}/users/{username}/orgs"
                        orr = requests.get(orgs_url, headers=headers)
                        if orr.status_code == 200:
                            orgs = [o.get('login', '') for o in orr.json()]
                            if any('BMW' in o.upper() for o in orgs):
                                confidence += 2
                    except Exception:
                        orgs = []

                    # --- MODIFICATION 2 ---
                    # Only add profiles if confidence score is greater than 3
                    if confidence >= 3:
                        profile = {
                            'username': username,
                            'name': user_details.get('name', ''),
                            'url': user_details.get('html_url', ''),
                            'bio': bio,
                            'company': company,
                            'location': location,
                            'public_repos': user_details.get('public_repos', 0),
                            'followers': user_details.get('followers', 0),
                            'orgs': orgs,
                            'confidence_score': confidence
                        }

                        calculate_skill_score(profile, pdf_text, skills_keywords, weights)
                        all_users.append(profile)
                        print(json.dumps(profile, indent=2))
                        print("-" * 50)
                    # --- END MODIFICATION 2 ---

                if not users:
                    break  # no more results for this query
            except requests.exceptions.RequestException as e:
                print(f"Error during search: {e}")
                time.sleep(5)
                continue

            # Respect GitHub API rate limits between pages
            time.sleep(1)
            
    return all_users


def calculate_skill_score(profile, pdf_text, SKILL_KEYWORDS=None, WEIGHTS=None):
    """
    Compute skill scores for a GitHub profile based on bio, company, PDF content,
    and GitHub commit analysis.
    """
    bio_text = (profile.get("bio") or "").lower()
    company_text = (profile.get("company") or "").lower()
    pdf_text = (pdf_text or "").lower()
    username = profile.get("username", "")

    if WEIGHTS is None:
        WEIGHTS = {
            "bio": 2,
            "pdf": 3,
            "bmw_affiliation": 5,
            "commit_evidence": 4  # New weight for commit-based evidence
        }

    # Initialize skills dictionary
    skills_found = {}
    if SKILL_KEYWORDS:
        for skill in SKILL_KEYWORDS:
            skills_found[skill] = 0

    # 1. Score from bio/profile
    for skill, score in skills_found.items():
        s = skill.lower()
        if s in bio_text:
            skills_found[skill] += WEIGHTS["bio"]
            print(f"Found skill '{skill}' in bio")

   

    # 3. Score from commit analysis
    token = os.environ.get('GITHUB_TOKEN')
    commit_analysis = None
    try:
        if username:  # Only analyze if we have a username
            # Pass the SKILL_KEYWORDS coming from the caller so commit analysis
            # generates patterns and scores only for the requested skills.
            commit_analysis = analyze_user_skills(username, token, skills=SKILL_KEYWORDS)
            if isinstance(commit_analysis, dict) and "skills" in commit_analysis and not "error" in commit_analysis:
                commit_skills = commit_analysis["skills"]
                for skill, commit_score in commit_skills.items():
                    if not SKILL_KEYWORDS:  # If no keywords provided, use commit skills directly
                        skills_found[skill] = commit_score
                        continue
                        
                    # Map commit analysis skills to our keyword set
                    matching_keywords = [
                        k for k in SKILL_KEYWORDS
                        if k.lower() in skill.lower() or skill.lower() in k.lower()
                    ]
                    for k in matching_keywords:
                        # Normalize commit score (0-10) to our weight scale
                        normalized_score = (commit_score / 10.0) * WEIGHTS.get("commit_evidence", 4)
                        skills_found[k] += normalized_score
                        print(f"Found skill '{k}' in commits (score: {normalized_score:.1f})")
                print(f"Analyzed {commit_analysis.get('total_commits_analyzed', 0)} commits for {username}")
    except Exception as e:
        print(f"Commit analysis failed for {username}: {e}")
        # Store error for debugging
        profile["commit_analysis_error"] = str(e)

    # 4. BMW affiliation bonus
    bmw_bonus = WEIGHTS["bmw_affiliation"] if "bmw" in company_text or "bmw" in bio_text else 0

    # Calculate total score and store results
    total_score = sum(skills_found.values()) + bmw_bonus
    
    # Add analysis results to profile
    profile["skills_found"] = skills_found
    profile["skill_score"] = total_score
    
    # Safely check commit analysis results
    has_commit_analysis = False
    if 'commit_analysis' in locals():
        if isinstance(commit_analysis, dict) and "skills" in commit_analysis:
            has_commit_analysis = True
            profile["commit_analysis"] = {
                "skills": commit_analysis["skills"],
                "total_commits": commit_analysis.get("total_commits_analyzed", 0)
            }
    
    profile["skill_sources"] = {
        "from_bio": bool(bio_text),
        "from_pdf": bool(pdf_text),
        "from_commits": has_commit_analysis
    }
    
    return profile



def save_results(profiles: List[Dict[str, Any]], filename: str = "github_candidates.json") -> None:
    """
    Saves the found profiles to a JSON file with timestamp.
    
    Args:
    - profiles: List of profile dictionaries
    - filename: Output filename
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = "outputs"
    
    # Create outputs directory if it doesn't exist
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Add timestamp to filename
    filename_with_timestamp = f"{output_dir}/{timestamp}_{filename}"
    
    with open(filename_with_timestamp, 'w', encoding='utf-8') as f:
        json.dump({
            'timestamp': timestamp,
            'total_profiles': len(profiles),
            'profiles': profiles
        }, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to: {filename_with_timestamp}")
    print(f"Total profiles found: {len(profiles)}")

if __name__ == "__main__":
    # Search with increased limits for more comprehensive results
    try:
        profiles = search_github_bmw_profiles(per_page=30, max_pages=3)
        
        if not profiles:
            print("No profiles found.")
            profiles = []  # Ensure we save empty results too
            
        # Always save results, even if empty
        save_results(profiles)
        print(f"\nFound {len(profiles)} profiles")
        
        if profiles:
            # Print summary statistics
            locations = {}
            for profile in profiles:
                loc = profile.get('location', 'Unknown')
                locations[loc] = locations.get(loc, 0) + 1
            
            print("\nLocation distribution:")
            for loc, count in sorted(locations.items(), key=lambda x: x[1], reverse=True):
                print(f"{loc}: {count} profiles")
                
    except Exception as e:
        print(f"Error during execution: {e}")
        # Save error state to JSON
        error_result = {
            'timestamp': datetime.now().strftime("%Y%m%d_%H%M%S"),
            'error': str(e),
            'profiles': []
        }
        with open('outputs/error_github_candidates.json', 'w', encoding='utf-8') as f:
            json.dump(error_result, f, indent=2, ensure_ascii=False)