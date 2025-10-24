"""
collect_bmw_people.py

Requirements:
  pip install requests pandas python-levenshtein

Purpose:
  - Query GitHub, ORCID, Lens for public items mentioning BMW/BMW Group
  - Normalize basic fields (name, source_type, source_url, date)
  - Do fuzzy dedupe on names + provenance retention
  - Export results to CSV

Edit: set the API tokens below before running.
"""

import time
import requests
import pandas as pd
from urllib.parse import quote_plus
import csv
import hashlib
try:
    # optional (faster fuzzy matching)
    import Levenshtein
    def similarity(a,b):
        return Levenshtein.ratio(a or "", b or "")
except Exception:
    # fallback simple ratio
    def similarity(a,b):
        a = (a or "").lower()
        b = (b or "").lower()
        if not a and not b: return 1.0
        if not a or not b: return 0.0
        # simple char overlap
        s = sum(1 for ch in set(a) if ch in b)
        return s / max(len(set(a)),1)

# -----------------------
# CONFIG / API TOKENS
# -----------------------
GITHUB_TOKEN = "ghp_xxxREPLACE_WITH_YOURSxxx"
ORCID_CLIENT_ID = "REPLACE"
ORCID_CLIENT_SECRET = "REPLACE"
LENS_API_KEY = "REPLACE"   # Lens usually expects 'Authorization: Bearer <key>' or similar

# Basic query keywords to find BMW-affiliated outputs
BMW_KEYWORDS = ['BMW', 'BMW Group', 'BMW-Group', 'BMW AG', 'Bayerische Motoren Werke']

# -----------------------
# HELPERS
# -----------------------
def add_record(out_list, full_name, title, affiliation, source_type, source_url, date, extra):
    rec = {
        "full_name": full_name or "",
        "title": title or "",
        "affiliation": affiliation or "",
        "source_type": source_type,
        "source_url": source_url,
        "date": date or "",
        "extra": extra or "",
        # provenance fingerprint to help trace origin
        "id": hashlib.sha1((source_url or "").encode("utf8")).hexdigest()[:12]
    }
    out_list.append(rec)

def write_csv(records, filename="bmw_public_people.csv"):
    df = pd.DataFrame(records)
    df.to_csv(filename, index=False)
    print(f"Saved {len(df)} records -> {filename}")

# -----------------------
# GITHUB: search users, search code and org repos
# -----------------------
GITHUB_API_BASE = "https://api.github.com"

def github_headers():
    h = {"Accept":"application/vnd.github+json"}
    if GITHUB_TOKEN and not GITHUB_TOKEN.startswith("REPLACE"):
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
        h["X-GitHub-Api-Version"] = "2022-11-28"
    return h

def search_github_users_by_company(company_query, per_page=30, max_pages=2):
    # uses search/users?q=company:BMW or in:bio "BMW"
    results = []
    # Example search: company:"BMW" OR in:bio BMW
    q = f'company:"{company_query}" OR in:bio "{company_query}"'
    for page in range(1, max_pages+1):
        url = f"{GITHUB_API_BASE}/search/users?q={quote_plus(q)}&per_page={per_page}&page={page}"
        r = requests.get(url, headers=github_headers(), timeout=30)
        if r.status_code!=200:
            print("GitHub user search error", r.status_code, r.text)
            break
        jr = r.json()
        items = jr.get("items", [])
        for it in items:
            # fetch profile
            profile = requests.get(it["url"], headers=github_headers(), timeout=30).json()
            results.append(profile)
        # be polite
        time.sleep(1)
    return results

def get_org_repos(org="BMW-Group", per_page=50, max_pages=5):
    out = []
    for page in range(1, max_pages+1):
        url = f"{GITHUB_API_BASE}/orgs/{org}/repos?per_page={per_page}&page={page}"
        r = requests.get(url, headers=github_headers(), timeout=30)
        if r.status_code!=200:
            break
        out.extend(r.json())
        time.sleep(0.5)
    return out

# -----------------------
# ORCID: obtain token (client credentials) + search registry
# -----------------------
ORCID_AUTH_URL = "https://orcid.org/oauth/token"
ORCID_SEARCH_URL = "https://pub.orcid.org/v3.0/search/"  # returns XML/JSON depending on Accept

def get_orcid_token(client_id, client_secret):
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials"
    }
    headers = {"Accept":"application/json"}
    r = requests.post(ORCID_AUTH_URL, data=data, headers=headers, timeout=30)
    if r.status_code!=200:
        raise RuntimeError("ORCID token error: " + r.text)
    return r.json()["access_token"]

def search_orcid_by_affiliation(affil_query, rows=50):
    # Example Solr query documented by ORCID. We ask for JSON.
    token = get_orcid_token(ORCID_CLIENT_ID, ORCID_CLIENT_SECRET)
    headers = {"Accept":"application/json", "Authorization": f"Bearer {token}"}
    # sample query: 'affiliation-org-name:"BMW"'
    q = f'affiliation-org-name:"{affil_query}"'
    url = ORCID_SEARCH_URL + f"?q={quote_plus(q)}&rows={rows}"
    r = requests.get(url, headers=headers, timeout=30)
    if r.status_code!=200:
        print("ORCID search failed", r.status_code, r.text)
        return []
    return r.json().get("result", [])

# -----------------------
# LENS: patent and scholarly search (POST)
# -----------------------
LENS_API_BASE = "https://api.lens.org"

def lens_headers():
    h = {"Accept":"application/json", "Content-Type":"application/json"}
    if LENS_API_KEY and not LENS_API_KEY.startswith("REPLACE"):
        h["Authorization"] = f"Bearer {LENS_API_KEY}"
    return h

def lens_search_patents(query_terms, limit=50):
    url = f"{LENS_API_BASE}/patent/search"
    payload = {
        "query": {
            "terms": {
                "abstract": [query_terms],
                "title": [query_terms],
                "claims": [query_terms]
            }
        },
        "size": limit
    }
    r = requests.post(url, headers=lens_headers(), json=payload, timeout=30)
    if r.status_code!=200:
        print("Lens patent search error", r.status_code, r.text)
        return []
    return r.json().get("data", {}).get("results", [])

def lens_search_scholarly(query_terms, limit=50):
    url = f"{LENS_API_BASE}/scholarly/search"
    payload = {"query": {"terms": {"title":[query_terms],"abstract":[query_terms],"keywords":[query_terms] }}, "size": limit}
    r = requests.post(url, headers=lens_headers(), json=payload, timeout=30)
    if r.status_code!=200:
        print("Lens scholarly search error", r.status_code, r.text)
        return []
    return r.json().get("data", {}).get("results", [])

# -----------------------
# NORMALIZE + DEDUPE
# -----------------------
def normalize_name(name):
    if not name:
        return ""
    # simple normalization: strip, collapse whitespace
    return " ".join(name.replace(",", "").split())

def dedupe_records(records, name_threshold=0.85):
    # cluster by name similarity first; preserve all source URLs in 'extra'
    clusters = []
    for rec in records:
        name = normalize_name(rec.get("full_name",""))
        placed = False
        for c in clusters:
            # compute similarity with cluster canonical name
            if similarity(name, c["canonical_name"]) >= name_threshold:
                # merge: append source_url into extra provenance
                c["records"].append(rec)
                c["source_urls"].append(rec.get("source_url"))
                c["affiliations"].add(rec.get("affiliation") or "")
                placed = True
                break
        if not placed:
            clusters.append({
                "canonical_name": name,
                "records": [rec],
                "source_urls": [rec.get("source_url")],
                "affiliations": set([rec.get("affiliation") or ""])
            })
    # produce merged records
    merged = []
    for c in clusters:
        first = c["records"][0]
        merged_rec = {
            "full_name": c["canonical_name"],
            "title": first.get("title",""),
            "affiliation": "; ".join(sorted([a for a in c["affiliations"] if a])),
            "source_type": first.get("source_type","mixed"),
            "source_url": "; ".join(sorted(set(c["source_urls"]))),
            "date": first.get("date",""),
            "extra": "; ".join([r.get("extra","") for r in c["records"]])
        }
        merged.append(merged_rec)
    return merged

# -----------------------
# ORCHESTRATE
# -----------------------
def run_pipeline():
    out = []
    # 1) GitHub users searching for company/bio mentions
    for kw in BMW_KEYWORDS:
        print("Searching GitHub users for:", kw)
        users = search_github_users_by_company(kw, per_page=30, max_pages=2)
        for u in users:
            name = u.get("name") or u.get("login")
            company = u.get("company") or ""
            url = u.get("html_url") or u.get("url")
            add_record(out, name, "", company, "github_user", url, "", str(u.get("bio","")))
    # optionally also inspect BMW org repos for commit authors, contributors (omitted here for brevity)
    # 2) ORCID by affiliation
    try:
        print("Searching ORCID...")
        orcid_results = search_orcid_by_affiliation("BMW")
        for r in orcid_results:
            # ORCID search result format contains orcid-identifier and other fields
            orcid_id = r.get("orcid-identifier",{}).get("path","")
            # fetch detailed record
            rec_url = f"https://pub.orcid.org/v3.0/{orcid_id}"
            headers = {"Accept":"application/json"}
            token = get_orcid_token(ORCID_CLIENT_ID, ORCID_CLIENT_SECRET)
            headers["Authorization"] = f"Bearer {token}"
            rr = requests.get(rec_url, headers=headers, timeout=30)
            if rr.status_code==200:
                jr = rr.json()
                name = jr.get("person",{}).get("name",{})
                full_name = " ".join([name.get("given-names",{}).get("value",""), name.get("family-name",{}).get("value","")]).strip()
                # find employment affiliations
                affs = jr.get("activities-summary",{}).get("employments",{}).get("employment-summary",[])
                aff_str = "; ".join([a.get("organization",{}).get("name","") for a in affs])
                add_record(out, full_name, "", aff_str, "orcid", rec_url, "", "")
            time.sleep(0.2)
    except Exception as e:
        print("ORCID step error:", e)
    # 3) Lens patents and scholarly
    for kw in BMW_KEYWORDS:
        print("Searching Lens patents for:", kw)
        patents = lens_search_patents(kw, limit=50)
        for p in patents:
            title = p.get("title")
            applicants = p.get("applicants") or p.get("assignees") or []
            names = ", ".join([a.get("name","") for a in applicants]) if isinstance(applicants, list) else str(applicants)
            url = p.get("publication",{}).get("url") or p.get("id")
            add_record(out, "", title, names, "patent", url, p.get("publication_date") or p.get("date"), p.get("abstract",""))
        print("Searching Lens scholarly for:", kw)
        works = lens_search_scholarly(kw, limit=50)
        for w in works:
            title = w.get("title")
            authors = w.get("authors") or []
            authors_str = "; ".join([a.get("name","") for a in authors])
            url = w.get("id")
            add_record(out, authors_str.split(";")[0] if authors_str else "", title, authors_str, "scholar", url, w.get("year"), "")
        time.sleep(0.5)

    print("Raw records count:", len(out))
    merged = dedupe_records(out, name_threshold=0.82)
    print("After dedupe:", len(merged))
    write_csv(merged)

if __name__ == "__main__":
    run_pipeline()
