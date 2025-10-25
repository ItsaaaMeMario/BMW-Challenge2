import streamlit as st
import time
import os
from pathlib import Path
import requests
import json
import numpy as np
import matplotlib.pyplot as plt
import fitz
from openai import OpenAI
import functionCalling
import githubAPI

# ────────────────────────────────────────────────
# OPTIONAL IMPORT FOR CUSTOM PDF EXTRACTION
# ────────────────────────────────────────────────
try:
    from src.extract_pdf import extract_text_and_images
except Exception:
    try:
        from extract_pdf import extract_text_and_images
    except Exception:
        extract_text_and_images = None

# ────────────────────────────────────────────────
# STREAMLIT PAGE CONFIG
# ────────────────────────────────────────────────
st.set_page_config(page_title="BMW Expert Finder 🚗", page_icon="🚗", layout="wide")

# ────────────────────────────────────────────────
# STYLING
# ────────────────────────────────────────────────
st.markdown("""
    <style>
    body {
        background: linear-gradient(135deg, #000000, #1c1c1c);
        color: white;
        font-family: 'Poppins', sans-serif;
    }
    .main-title { text-align: center; color: #00ADEF; font-size: 42px; font-weight: 700; }
    .sub-title { text-align: center; color: #ccc; font-size: 18px; margin-bottom: 30px; }
    .pdf-box { background-color: #111; border-radius: 15px; padding: 20px; margin-bottom: 20px; }
    .chat-bubble { padding: 10px 16px; border-radius: 20px; margin: 6px 0; max-width: 80%; display: inline-block; }
    .user-bubble { background-color: #00ADEF; color: white; text-align: right; float: right; clear: both; }
    .bot-bubble { background-color: #333; color: white; text-align: left; float: left; clear: both; }
    </style>
""", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# HEADER
# ────────────────────────────────────────────────
st.markdown("<h1 class='main-title'>BMW Expert Finder 🚗</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-title'>AI-powered tool to identify BMW-affiliated experts using GitHub data and uploaded documents.</p>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# API KEY INPUT
# ────────────────────────────────────────────────
with st.expander("🔐 Enter your OpenAI API key to enable AI chat"):
    api_key = st.text_input("Enter your OpenAI API key:", type="password")
    if api_key:
        st.success("✅ API key loaded successfully!")

client = OpenAI(api_key=api_key) if api_key else None

# ────────────────────────────────────────────────
# PDF UPLOAD SECTION
# ────────────────────────────────────────────────
st.markdown("<div class='pdf-box'>", unsafe_allow_html=True)
uploaded_file = st.file_uploader("📄 Upload a BMW PDF (manual, research, or report)", type=["pdf"])
pdf_text = ""

if uploaded_file:
    st.success(f"✅ Uploaded: {uploaded_file.name}")
    file_bytes = uploaded_file.read()

    upload_dir = Path("outputs/uploaded_pdfs")
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / uploaded_file.name
    with open(saved_path, "wb") as f:
        f.write(file_bytes)

    if extract_text_and_images:
        try:
            ok = extract_text_and_images(str(saved_path), outdir="outputs")
            if ok:
                full_text_file = Path("outputs/full_text.txt")
                if full_text_file.exists():
                    pdf_text = full_text_file.read_text(encoding="utf-8")
                    st.info("📘 PDF content successfully extracted and analyzed.")
                else:
                    st.warning("⚠️ Extraction succeeded but text file not found.")
            else:
                st.error("⚠️ PDF extraction failed.")
        except Exception as e:
            st.error(f"⚠️ Error during PDF extraction: {e}")
    else:
        # fallback using PyMuPDF
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page in doc:
                pdf_text += page.get_text("text")
            st.info("📘 PDF content successfully extracted (PyMuPDF).")
        except Exception as e:
            st.error(f"⚠️ PDF extraction unavailable: {e}")
st.markdown("</div>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# SKILL SCORING SYSTEM
# ────────────────────────────────────────────────
skills = functionCalling.extract_skills_from_description("outputs/full_text.txt", client)
SKILL_KEYWORDS = skills["skills"]
print(skills)
WEIGHTS = {"bio": 2, "pdf": 3, "bmw_affiliation": 5}

def calculate_skill_score(profile, pdf_text):
    """Compute skill scores for a GitHub profile based on bio, company, and PDF content."""
    bio_text = (profile.get("bio") or "").lower()
    company_text = (profile.get("company") or "").lower()
    pdf_text = (pdf_text or "").lower()

    skills_found = {}
    for skill in SKILL_KEYWORDS:
        s = skill.lower()
        score = 0
        if s in bio_text:
            score += WEIGHTS["bio"]
        if s in pdf_text:
            score += WEIGHTS["pdf"]
        skills_found[skill] = score

    bmw_bonus = WEIGHTS["bmw_affiliation"] if "bmw" in company_text or "bmw" in bio_text else 0
    total_score = sum(skills_found.values()) + bmw_bonus
    profile["skills_found"] = skills_found
    profile["skill_score"] = total_score
    return profile

# ────────────────────────────────────────────────
# IMPROVED SKILL CHARTS (SAFE VERSION)
# ────────────────────────────────────────────────
def plot_skill_charts(skills_dict, expert_name):
    """Plot radar and bar charts for skill distribution with clear labels and error safety."""
    if not skills_dict:
        st.warning(f"⚠️ No skills found for {expert_name}, skipping chart.")
        return

    skills = list(skills_dict.keys())
    values = list(skills_dict.values())

    if not values or all(v == 0 for v in values):
        st.warning(f"⚠️ No valid skill values for {expert_name}, skipping chart.")
        return

    N = len(skills)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    values += values[:1]
    angles += angles[:1]

    fig = plt.figure(figsize=(14, 6), facecolor="#0f0f0f")
    ax1 = plt.subplot(1, 2, 1, polar=True)
    ax2 = plt.subplot(1, 2, 2)

    # Radar Chart
    ax1.set_facecolor("#1c1c1c")
    ax1.fill(angles, values, color="#00ADEF", alpha=0.3, label="Skill Level")
    ax1.plot(angles, values, color="#00ADEF", linewidth=2.5)
    ax1.set_xticks(angles[:-1])
    ax1.set_xticklabels([s.title() for s in skills], color='white', size=10)
    ax1.set_yticklabels([])
    ax1.set_title(f"{expert_name} — Skill Radar", color="#00ADEF", size=14, pad=20, weight='bold')
    ax1.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1), labelcolor='white')
    ax1.grid(color="gray", linestyle="dashed", linewidth=0.5, alpha=0.5)

    max_val = max(values) if values else 1
    for angle, val in zip(angles[:-1], values[:-1]):
        ax1.text(angle, val + max_val * 0.05, f"{int(val)}", ha='center', va='center', color='white', size=9)

    # Bar Chart
    ax2.set_facecolor("#1c1c1c")
    bars = ax2.barh(skills, values[:-1], color="#00ADEF", alpha=0.8)
    ax2.set_title("Skill Strength Comparison", color="white", size=13, pad=10)
    ax2.set_xlabel("Score (Weighted Skill Presence)", color="lightgray", size=10)
    ax2.set_ylabel("Skill", color="lightgray", size=10)
    ax2.tick_params(colors="white")

    for bar, val in zip(bars, values[:-1]):
        ax2.text(val + 0.2, bar.get_y() + bar.get_height()/2, f"{int(val)}", va='center', color='white', size=9)

    fig.text(0.5, -0.05,
             "Skill scores are derived from occurrences in the expert’s bio, company, and the uploaded BMW document.\n"
             "Higher values indicate stronger alignment with BMW-relevant skills.",
             ha='center', color='lightgray', fontsize=10)

    st.pyplot(fig)

# ────────────────────────────────────────────────
# GITHUB SEARCH FUNCTION
# ────────────────────────────────────────────────
def old_search_github_bmw_profiles(per_page=10, max_pages=1, pdf_text=""):
    base_url = "https://api.github.com"
    headers = {'Accept': 'application/vnd.github.v3+json'}
    all_users = []

    for page in range(1, max_pages + 1):
        params = {'q': 'BMW', 'type': 'user', 'per_page': per_page, 'page': page}
        res = requests.get(f"{base_url}/search/users", params=params, headers=headers)
        if res.status_code != 200:
            st.error(f"GitHub search failed ({res.status_code})")
            break

        users = res.json().get('items', [])
        for u in users:
            detail = requests.get(f"{base_url}/users/{u['login']}", headers=headers)
            if detail.status_code == 200:
                d = detail.json()
                bio = d.get('bio') or ''
                company = d.get('company') or ''
                if 'BMW' in bio.upper() or 'BMW' in company.upper():
                    profile = {
                        'username': d.get('login', ''),
                        'name': d.get('name', ''),
                        'url': d.get('html_url', ''),
                        'bio': bio,
                        'company': company,
                        'location': d.get('location', ''),
                        'email': d.get('email', '')
                    }
                    profile = calculate_skill_score(profile, pdf_text)
                    all_users.append(profile)

    all_users = sorted(all_users, key=lambda x: x["skill_score"], reverse=True)
    return all_users

# ────────────────────────────────────────────────
# DISPLAY SEARCH RESULTS (TOP 10)
# ────────────────────────────────────────────────
st.markdown("### 🔎 Search BMW Experts on GitHub")

if st.button("Search & Rank Experts"):
    with st.spinner("Fetching BMW-affiliated profiles and computing skill scores..."):
        results = githubAPI.search_github_bmw_profiles(per_page=10, max_pages=2, pdf_text=pdf_text)

    if results:
        st.success(f"✅ Found {len(results)} BMW-related profiles. Showing top 10:")
        for i, r in enumerate(results[:10], start=1):
            st.markdown(f"### 🏆 #{i}: [{r['name'] or r['username']}]({r['url']})")
            st.markdown(f"💼 **Company:** {r['company']}")
            st.markdown(f"📍 **Location:** {r['location'] or 'Unknown'}")
            st.markdown(f"💬 **Bio:** _{r['bio']}_")
            st.markdown(f"🔢 **Skill Score:** `{r['skill_score']}`")
            plot_skill_charts(r["skills_found"], r["name"] or r["username"])
            st.markdown("---")

        st.session_state["results"] = results[:10]
    else:
        st.warning("No BMW-affiliated GitHub profiles found.")

# ────────────────────────────────────────────────
# CHAT SECTION
# ────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": (
            "You are an expert BMW assistant that helps find skilled employees, "
            "analyze PDFs, and summarize GitHub developer data."
        )}
    ]

for msg in st.session_state.messages[1:]:
    role_class = "user-bubble" if msg["role"] == "user" else "bot-bubble"
    st.markdown(f"<div class='chat-bubble {role_class}'>{msg['content']}</div>", unsafe_allow_html=True)

if user_input := st.chat_input("Ask about BMW experts, skills, or project help..."):
    st.session_state.messages.append({"role": "user", "content": user_input})
    st.markdown(f"<div class='chat-bubble user-bubble'>{user_input}</div>", unsafe_allow_html=True)

    with st.spinner("BMW Assistant is thinking..."):
        context = ""
        if pdf_text:
            context += f"\nBMW PDF Reference:\n{pdf_text[:4000]}"
        if "results" in st.session_state:
            context += f"\nGitHub Expert Data:\n{json.dumps(st.session_state['results'][:3], indent=2)}"

        conversation = st.session_state.messages.copy()
        if context:
            conversation.append({"role": "system", "content": context})

        if not client:
            reply = "🔒 Please enter your OpenAI API key above to activate AI chat mode."
        else:
            try:
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=conversation,
                    temperature=0.7
                )
                reply = response.choices[0].message.content
            except Exception as e:
                reply = f"⚠️ Something went wrong: {e}"

        placeholder = st.empty()
        typed = ""
        for ch in reply:
            typed += ch
            placeholder.markdown(f"<div class='chat-bubble bot-bubble'>{typed}</div>", unsafe_allow_html=True)
            time.sleep(0.01)
        st.session_state.messages.append({"role": "assistant", "content": reply})

# ────────────────────────────────────────────────
# FOOTER
# ────────────────────────────────────────────────
st.markdown("<br><hr>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center; color:gray;'>💙 Built with GPT, Streamlit, Matplotlib & GitHub API | BMW Expert Finder</p>", unsafe_allow_html=True)
