"""
Analyze GitHub commit messages AND file types to extract and score technical skills,
respecting a configurable API call budget.
"""
import re
from typing import Dict, List, Any
import requests
import time
import os
import math # Neu: Für die Budget-Berechnung
from dotenv import load_dotenv
from pathlib import Path
from src import pattern_generator
import logging

# Load environment variables
env_path = Path(__file__).resolve().parent.parent / '.env'
load_dotenv(env_path)

# Initialize empty patterns dict - will be filled with generated patterns
SKILL_PATTERNS = {}

# Configure module logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')

# --- Skill-Mapping für Dateianalyse ---
EXTENSION_TO_SKILL = {
    '.py': 'Python', '.ipynb': 'Machine Learning', '.js': 'JavaScript',
    '.ts': 'TypeScript', '.jsx': 'React', '.tsx': 'React', '.vue': 'Vue.js',
    '.svelte': 'Svelte', '.java': 'Java', '.go': 'Go', '.rs': 'Rust',
    '.cs': 'C#', '.php': 'PHP', '.tf': 'Terraform', '.hcl': 'Terraform',
    'Dockerfile': 'Docker', '.yml': 'Kubernetes', '.yaml': 'Kubernetes',
    '.sh': 'Shell', '.swift': 'Swift', '.kt': 'Kotlin',
}

# ---
# METHODE 1: Detaillierte Analyse (mit Dateien) - TEUER
# ---

def analyze_commit_data_with_files(commit_data: List[Dict[str, Any]], weights: Dict[str, float]) -> Dict[str, Any]:
    """
    Analyze commits based on messages AND file types.
    """
    skill_scores = {skill: 0.0 for skill, pat in SKILL_PATTERNS.items() if pat}
    if not skill_scores:
        logger.debug("No valid skill patterns available to score commits.")
    total_commits = len(commit_data)
    
    for idx, commit in enumerate(commit_data):
        message = commit.get('message', '').lower()
        files = commit.get('files', [])
        recency_weight = weights["recency"] * ((idx + 1) / total_commits)
        
        # 1. Analyse der Commit-Nachricht
        for skill, pattern in SKILL_PATTERNS.items():
            if not pattern: continue
            try:
                matches = len(re.findall(pattern, message, re.IGNORECASE))
                if matches > 0:
                    skill_scores[skill] += matches * weights["explicit_mention"] * recency_weight
            except re.error as rex:
                logger.warning(f"Invalid regex for skill '{skill}': {pattern} -> {rex}")
                continue
        
        # 2. Analyse der Dateitypen
        detected_skills_from_files = set()
        for f in files:
            if not f: continue
            basename = os.path.basename(f)
            ext = os.path.splitext(f)[1].lower()
            
            if basename in EXTENSION_TO_SKILL:
                skill = EXTENSION_TO_SKILL[basename]
                if skill in skill_scores: detected_skills_from_files.add(skill)
            elif ext in EXTENSION_TO_SKILL:
                skill = EXTENSION_TO_SKILL[ext]
                if skill in skill_scores: detected_skills_from_files.add(skill)

        for skill in detected_skills_from_files:
             skill_scores[skill] += weights["file_type_mention"] * recency_weight
    
    # Normalisierung und Filterung (unverändert)
    if skill_scores:
        max_score = max(skill_scores.values())
        if max_score > 0:
            skill_scores = {s: min(10, (v / max_score) * 10) for s, v in skill_scores.items()}
    
    active_skills = {s: v for s, v in skill_scores.items() if v > 0}
    sorted_skills = dict(sorted(active_skills.items(), key=lambda x: x[1], reverse=True))
    
    return {
        "skills": sorted_skills,
        "total_commits_analyzed": total_commits,
        "metadata": {"weights_used": weights, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    }

def fetch_commit_data_with_files(username: str, token: str, max_repos: int, 
                                 commits_per_repo: int) -> List[Dict[str, Any]]:
    """
    Fetch commit messages AND files. (API-intensiv)
    Gesamtaufrufe = 1 (Repo-Liste) + max_repos * (1 (Commit-Liste) + commits_per_repo (Details))
    """
    headers = {'Accept': 'application/vnd.github.v3+json', 'User-Agent': 'BMW-Profile-Analyzer', 'Authorization': f'token {token}'}
    base_url = "https://api.github.com"
    all_commit_data = []
    
    total_calls_planned = 1 + max_repos * (1 + commits_per_repo)
    logger.info(f"Preparing detailed analysis. API Budget: {total_calls_planned} calls ({max_repos} repos, {commits_per_repo} commits/repo).")

    try:
        # 1. Repos abrufen (1 Aufruf)
        repos_url = f"{base_url}/users/{username}/repos"
        repos_params = {'sort': 'updated', 'direction': 'desc', 'per_page': max_repos}
        repos_response = requests.get(repos_url, headers=headers, params=repos_params)
        repos_response.raise_for_status()
        repos = repos_response.json()
        
        for repo in repos:
            if repo.get('fork'): continue
            repo_name = repo['full_name']
                
            # 2a. Commit-Liste abrufen (1 Aufruf pro Repo)
            commits_list_url = f"{base_url}/repos/{repo_name}/commits"
            commits_params = {'per_page': commits_per_repo}
            commits_list_response = requests.get(commits_list_url, headers=headers, params=commits_params)
            
            if commits_list_response.status_code != 200: continue
            commits_list = commits_list_response.json()

            # 2b. Commit-Details abrufen (commits_per_repo Aufrufe pro Repo)
            for commit_summary in commits_list:
                commit_sha = commit_summary.get('sha')
                if not commit_sha: continue
                commit_detail_url = f"{base_url}/repos/{repo_name}/commits/{commit_sha}"
                
                try:
                    detail_response = requests.get(commit_detail_url, headers=headers)
                    detail_response.raise_for_status()
                    commit_detail = detail_response.json()
                    
                    message = commit_detail.get('commit', {}).get('message', '')
                    files = [f.get('filename', '') for f in commit_detail.get('files', []) if f.get('filename')]
                    
                    all_commit_data.append({"message": message, "files": files})
                    time.sleep(0.05) # Rate-Limit schonen

                except requests.RequestException as re:
                    logger.warning(f"Failed to fetch detail for commit {commit_sha}: {re}")
                    if detail_response.status_code == 403:
                        logger.error("Rate limit likely exceeded. Aborting.")
                        return all_commit_data

    except requests.RequestException as e:
        logger.error(f"Error fetching data: {e}")
    
    return all_commit_data

# ---
# METHODE 2: Nur-Nachrichten-Analyse - (Fallback) - BILLIG
# ---

def analyze_commit_messages_only(commit_messages: List[str], weights: Dict[str, float]) -> Dict[str, Any]:
    """
    Analyze a list of commit messages only (Fallback-Version).
    """
    skill_scores = {skill: 0.0 for skill, pat in SKILL_PATTERNS.items() if pat}
    total_commits = len(commit_messages)
    
    for idx, message in enumerate(commit_messages):
        if not message: continue
        message = message.lower()
        recency_weight = weights["recency"] * ((idx + 1) / total_commits)
        
        for skill, pattern in SKILL_PATTERNS.items():
            if not pattern: continue
            try:
                matches = len(re.findall(pattern, message, re.IGNORECASE))
                if matches > 0:
                    skill_scores[skill] += matches * weights["explicit_mention"] * recency_weight
            except re.error as rex:
                logger.warning(f"Invalid regex for skill '{skill}': {pattern} -> {rex}")
                continue
    
    # Normalisierung und Filterung
    if skill_scores:
        max_score = max(skill_scores.values())
        if max_score > 0:
            skill_scores = {s: min(10, (v / max_score) * 10) for s, v in skill_scores.items()}
    
    active_skills = {s: v for s, v in skill_scores.items() if v > 0}
    sorted_skills = dict(sorted(active_skills.items(), key=lambda x: x[1], reverse=True))
    
    return {
        "skills": sorted_skills,
        "total_commits_analyzed": total_commits,
        "metadata": {"weights_used": weights, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    }

def fetch_commit_messages_only(username: str, token: str, max_repos: int, 
                               commits_per_repo: int) -> List[str]:
    """
    Fetch recent commit messages only. (API-schonend)
    Gesamtaufrufe = 1 (Repo-Liste) + max_repos * (1 (Commit-Liste))
    """
    headers = {'Accept': 'application/vnd.github.v3+json', 'User-Agent': 'BMW-Profile-Analyzer'}
    if token:
        headers['Authorization'] = f'token {token}'
    
    base_url = "https://api.github.com"
    all_messages = []
    
    total_calls_planned = 1 + max_repos
    logger.info(f"Preparing message-only analysis. API Budget: {total_calls_planned} calls.")

    try:
        # 1. Repos abrufen (1 Aufruf)
        repos_url = f"{base_url}/users/{username}/repos"
        repos_params = {'sort': 'updated', 'direction': 'desc', 'per_page': max_repos}
        repos_response = requests.get(repos_url, headers=headers, params=repos_params)
        repos_response.raise_for_status()
        repos = repos_response.json()
        
        # 2. Für jedes Repo: Commit-Liste abrufen (1 Aufruf pro Repo)
        for repo in repos:
            if repo.get('fork'): continue
            
            commits_url = f"{base_url}/repos/{repo['full_name']}/commits"
            commits_params = {'per_page': commits_per_repo}
            
            commits_response = requests.get(commits_url, headers=headers, params=commits_params)
            
            if commits_response.status_code == 200:
                commits = commits_response.json()
                messages = [c.get('commit', {}).get('message', '') for c in commits if c.get('commit', {}).get('message')]
                all_messages.extend(messages)
            
            time.sleep(0.1) # Rate-Limit schonen
            
    except requests.RequestException as e:
        logger.error(f"Error fetching commit messages: {e}")
        
    return all_messages


# ---
# Haupt-Orchestrierungsfunktion
# ---

def analyze_user_skills(username: str, github_token: str = None, skills: List[str] = None, 
                        max_api_calls: int = 50) -> Dict[str, Any]:
    """
    Complete analysis of a user's GitHub commits, respecting an API call limit.
    
    Args:
        username: GitHub username
        github_token: Optional GitHub API token (recommended)
        skills: List of skills to analyze for.
        max_api_calls: Maximum API calls to spend (default: 50).
    
    Returns:
        Dict containing scored skills and analysis details
    """
    global SKILL_PATTERNS
    
    # 1. Pattern-Generierung (unverändert)
    if skills:
        logger.info("analyze_user_skills called with skills: %s", skills)
        try:
            new_patterns = pattern_generator.generate_skill_patterns(skills)
            if new_patterns:
                SKILL_PATTERNS = new_patterns
                logger.info("Generated %d patterns", len(new_patterns))
            else:
                SKILL_PATTERNS = {skill: re.escape(skill.lower()) for skill in skills}
        except Exception as e:
            logger.warning("Could not generate patterns: %s", e)
            SKILL_PATTERNS = {skill: re.escape(skill.lower()) for skill in skills}
    elif not SKILL_PATTERNS:
        # Versuche, Standard-Patterns zu laden
        try:
            SKILL_PATTERNS = pattern_generator.generate_skill_patterns(None)
            if not SKILL_PATTERNS:
                return {"error": "No skills specified and default pattern generation failed.", "skills": {}, "total_commits_analyzed": 0}
            logger.info("Loaded %d default patterns", len(SKILL_PATTERNS))
        except Exception as e:
            return {"error": f"Default pattern generation failed: {e}", "skills": {}, "total_commits_analyzed": 0}

    # 2. NEU: API-Budget-Berechnung und Strategie-Auswahl
    
    # Wir priorisieren Breite (mehr Repos)
    max_repos_to_analyze = 8
    analysis_type = "message_only" # Standard-Fallback
    results = {}
    
    # Formel für Dateianalyse: Budget = 1 + N * (1 + M)
    # Wobei N = Repos, M = Commits/Repo
    # Wir lösen nach M auf: M = floor( ( (Budget - 1) / N ) - 1 )
    
    commits_per_repo_for_files = math.floor( ((max_api_calls - 1) / max_repos_to_analyze) - 1 )
    
    if commits_per_repo_for_files >= 1 and github_token:
        # --- STRATEGIE 1: Detaillierte Dateianalyse ---
        analysis_type = "detailed_with_files"
        weights = {"explicit_mention": 2.0, "file_type_mention": 3.0, "recency": 1.5}
        
        commit_data = fetch_commit_data_with_files(
            username=username,
            token=github_token,
            max_repos=max_repos_to_analyze,
            commits_per_repo=commits_per_repo_for_files
        )
        if not commit_data:
            return {"error": "No commit data found", "skills": {}, "total_commits_analyzed": 0}
        
        results = analyze_commit_data_with_files(commit_data, weights)
        results["analysis_type"] = f"Detailed (Files) ({len(commit_data)} commits)"

    else:
        # --- STRATEGIE 2: Fallback auf Nur-Nachrichten-Analyse ---
        if not github_token:
            logger.warning("No GitHub token. Falling back to message-only analysis.")
        else:
            logger.warning(f"API limit {max_api_calls} too low for file analysis. Falling back to message-only analysis.")
        
        analysis_type = "message_only"
        weights = {"explicit_mention": 2.0, "frequency": 1.0, "recency": 1.5} # file_type_mention hier nicht relevant
        
        # Budget für Nur-Nachrichten: 1 + N
        # N = Budget - 1
        repos_for_message_analysis = min(max_repos_to_analyze, max_api_calls - 1)
        commits_to_get_per_repo = 50 # Wir können viele Nachrichten holen, da es derselbe API-Aufruf ist
        
        if repos_for_message_analysis < 1:
             return {"error": f"API limit {max_api_calls} too low.", "skills": {}, "total_commits_analyzed": 0}

        messages = fetch_commit_messages_only(
            username=username,
            token=github_token,
            max_repos=repos_for_message_analysis,
            commits_per_repo=commits_to_get_per_repo
        )
        if not messages:
            return {"error": "No commit messages found", "skills": {}, "total_commits_analyzed": 0}
        
        results = analyze_commit_messages_only(messages, weights)
        results["analysis_type"] = f"Message-Only ({len(messages)} commits)"


    # 3. Ergebnisse aufbereiten
    results["summary"] = {
        "top_skills": list(results["skills"].keys())[:5],
        "commit_count": results["total_commits_analyzed"],
        "analyzed_at": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    
    return results


if __name__ == "__main__":
    username = "ItsaaaMeMario"
    token = os.getenv("GITHUB_TOKEN")
    
    skills_to_analyze = [
        "Python", "Machine Learning", "Docker", "Kubernetes", 
        "JavaScript", "Go", "React"
    ]
    
    print(f"Analyzing user '{username}' for skills: {skills_to_analyze}")
    
    # --- Beispiel 1: Mit ausreichend Budget (50) ---
    print("\n--- Analyse mit 50 API Calls (sollte Dateianalyse durchführen) ---")
    start_time = time.time()
    results_50 = analyze_user_skills(username, token, skills=skills_to_analyze, max_api_calls=50)
    end_time = time.time()
    
    print(f"Analysis complete in {end_time - start_time:.2f} seconds.")
    print(f"Analysis Type: {results_50.get('analysis_type')}")
    print("-" * 40)
    
    if "error" in results_50:
        print(f"Error: {results_50['error']}")
    else:
        print(f"Analyzed {results_50['total_commits_analyzed']} commits\n")
        print("Top Skills (score out of 10):")
        for skill, score in results_50["skills"].items():
            print(f"{skill:20} {score:.1f}")

    # --- Beispiel 2: Mit niedrigem Budget (10) ---
    print("\n--- Analyse mit 10 API Calls (sollte Fallback durchführen) ---")
    start_time = time.time()
    results_10 = analyze_user_skills(username, token, skills=skills_to_analyze, max_api_calls=10)
    end_time = time.time()

    print(f"Analysis complete in {end_time - start_time:.2f} seconds.")
    print(f"Analysis Type: {results_10.get('analysis_type')}")
    print("-" * 40)
    
    if "error" in results_10:
        print(f"Error: {results_10['error']}")
    else:
        print(f"Analyzed {results_10['total_commits_analyzed']} commits\n")
        print("Top Skills (score out of 10):")
        for skill, score in results_10["skills"].items():
            print(f"{skill:20} {score:.1f}")