import streamlit as st
import time
import tempfile
import os
from pathlib import Path
import requests
import json
import matplotlib.pyplot as plt
import numpy as np
import fitz
from openai import OpenAI

# Use the project's PDF extractor which prefers pdfplumber and OCR fallback
try:
    from src.extract_pdf import extract_text_and_images
except Exception:
    try:
        from extract_pdf import extract_text_and_images
    except Exception:
        extract_text_and_images = None

# ────────────────────────────────────────────────
# STREAMLIT CONFIG
# ────────────────────────────────────────────────
st.set_page_config(page_title="BMW Expert Finder 🚗", page_icon="🚗", layout="wide")

# ────────────────────────────────────────────────
# PAGE STYLE
# ────────────────────────────────────────────────
st.markdown("""
    <style>
    body {
        background: linear-gradient(135deg, #000000, #1a1a1a);
        color: white;
        font-family: 'Poppins', sans-serif;
    }
    .main-title { text-align: center; color: #00ADEF; font-size: 42px; font-weight: 700; }
    .sub-title { text-align: center; color: #ccc; font-size: 18px; margin-bottom: 30px; }
    .chat-bubble { padding: 10px 16px; border-radius: 20px; margin: 6px 0; max-width: 80%; display: inline-block; }
    .user-bubble { background-color: #00ADEF; color: white; text-align: right; float: right; clear: both; }
    .bot-bubble { background-color: #333; color: white; text-align: left; float: left; clear: both; }
    .pdf-box { background-color: #111; border-radius: 15px; padding: 20px; margin-bottom: 20px; }
    </style>
""", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# HEADER
# ────────────────────────────────────────────────
st.markdown("<h1 class='main-title'>BMW Expert Finder 🚗</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-title'>AI-powered system to identify BMW-affiliated experts based on GitHub data and uploaded documents.</p>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# API KEY INPUT
# ────────────────────────────────────────────────
with st.expander("🔐 Enter your OpenAI API key to enable AI chat"):
    api_key = st.text_input("Enter your OpenAI API key:", type="password")
    if api_key:
        st.success("✅ API key loaded successfully!")

client = OpenAI(api_key=api_key) if api_key else None

# ────────────────────────────────────────────────
# PDF UPLOAD
# ────────────────────────────────────────────────
st.markdown("<div class='pdf-box'>", unsafe_allow_html=True)
uploaded_file = st.file_uploader("📄 Upload a BMW PDF (manual, research, or report)", type=["pdf"])

pdf_text = ""
if uploaded_file:
    st.success(f"✅ Uploaded: {uploaded_file.name}")
    file_bytes = uploaded_file.read()

    upload_dir = Path("outputs") / "uploaded_pdfs"
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / uploaded_file.name
    with open(saved_path, "wb") as f:
        f.write(file_bytes)

    if extract_text_and_images is not None:
        try:
            ok = extract_text_and_images(str(saved_path), outdir="outputs")
            if ok:
                full_text_file = Path("outputs") / "full_text.txt"
                if full_text_file.exists():
                    pdf_text = full_text_file.read_text(encoding="utf-8")
                    st.info("📘 PDF content successfully extracted and analyzed.")
                else:
                    st.warning("⚠️ Extraction succeeded but 'outputs/full_text.txt' not found.")
            else:
                st.error("⚠️ PDF extraction failed. Ensure required libraries (pdfplumber, PyPDF2) are installed.")
        except Exception as e:
            st.error(f"⚠️ Error during PDF extraction: {e}")
    else:
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page in doc:
                pdf_text += page.get_text("text")
            st.info("📘 PDF content successfully extracted (PyMuPDF). You can now ask about it!")
        except Exception as e:
            st.error("⚠️ PDF extraction is not available. Install 'pymupdf' or 'pdfplumber' in your environment.")
            st.write(str(e))
st.markdown("</div>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# SKILL SCORING LOGIC
# ────────────────────────────────────────────────
SKILL_KEYWORDS = [
    "AI", "Machine Learning", "Data Science", "Python", "Deep Learning",
    "Computer Vision", "Autonomous Driving", "Unity", "Unreal Engine",
    "Game Design", "AR", "VR", "Infotainment", "C++", "ROS", "Simulation",
    "Embedded Systems", "Reinforcement Learning", "Generative AI"
]

WEIGHTS = {"bio": 2, "pdf": 3, "bmw_affiliation": 5}

def calculate_skill_score(profile, pdf_text):
    bio_text = (profile.get("bio") or "").lower()
    company_text = (profile.get("company") or "").lower()
    pdf_text = (pdf_text or "").lower()

    skills_found = {}
    for skill in SKILL_KEYWORDS:
        skill_lower = skill.lower()
        count = 0
        if skill_lower in bio_text:
            count += WEIGHTS["bio"]
        if skill_lower in pdf_text:
            count += WEIGHTS["pdf"]
        skills_found[skill] = count

    bmw_bonus = WEIGHTS["bmw_affiliation"] if "bmw" in company_text or "bmw" in bio_text else 0
    total_score = sum(skills_found.values()) + bmw_bonus

    profile["skills_found"] = skills_found
    profile["skill_score"] = total_score
    return profile

# ────────────────────────────────────────────────
# BEAUTIFUL RADAR CHART FUNCTION
# ────────────────────────────────────────────────
def plot_skill_radar(skills_dict, expert_name):
    """Plot a beautiful radar chart showing the expert's skill strengths."""
    skills = list(skills_dict.keys())
    values = list(skills_dict.values())
    N = len(skills)

    # Close radar loop
    values += values[:1]
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]

    # Match dark Streamlit theme
    plt.style.use('seaborn-v0_8-darkgrid')
    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))
    fig.patch.set_facecolor("#0e1117")

    # Fill and line
    ax.fill(angles, values, color="#00ADEF", alpha=0.25)
    ax.plot(angles, values, color="#00ADEF", linewidth=2.5)

    # Labels and grid
    ax.set_yticklabels([])
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(skills, color='white', size=9, fontweight='bold')
    ax.tick_params(colors='gray', labelsize=8)
    ax.grid(color="gray", linestyle="dotted", linewidth=0.7, alpha=0.6)
    ax.spines['polar'].set_color('#00ADEF')

    # Title and mean annotation
    ax.set_title(
        f"{expert_name} — Skill Strength Radar",
        color="#00ADEF", fontsize=13, fontweight='bold', pad=20
    )
    mean_skill = np.mean(values[:-1])
    ax.text(0.5, -0.2, f"Average Skill Score: {mean_skill:.1f}",
            transform=ax.transAxes, color='white', fontsize=10, ha='center')

    st.pyplot(fig)

    # Explanation
    st.markdown(
        f"""
        <p style='color:#ccc; font-size:13px;'>
        🧭 This radar chart visualizes <b>{expert_name}'s</b> skill strengths based on
        detected keywords in their GitHub bio and the uploaded BMW PDF. <br>
        Each spoke represents a technical area such as <i>AI</i>, <i>ROS</i>, or <i>Simulation</i> — 
        longer spokes indicate higher relevance or frequency in their profile and document.
        </p>
        """,
        unsafe_allow_html=True
    )

# ────────────────────────────────────────────────
# GITHUB SEARCH
# ────────────────────────────────────────────────
def search_github_bmw_profiles(per_page=10, max_pages=1, pdf_text=""):
    base_url = "https://api.github.com"
    search_url = f"{base_url}/search/users"
    headers = {'Accept': 'application/vnd.github.v3+json'}

    all_users = []
    for page in range(1, max_pages + 1):
        params = {'q': 'BMW', 'type': 'user', 'per_page': per_page, 'page': page}
        response = requests.get(search_url, params=params, headers=headers)
        if response.status_code != 200:
            st.error(f"GitHub search failed (HTTP {response.status_code})")
            break

        users = response.json().get('items', [])
        for user in users:
            detail_url = f"{base_url}/users/{user['login']}"
            ures = requests.get(detail_url, headers=headers)
            if ures.status_code == 200:
                d = ures.json()
                bio = d.get('bio') or 'No bio'
                company = d.get('company') or 'No company'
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
        if not users:
            break

    return sorted(all_users, key=lambda x: x["skill_score"], reverse=True)

# ────────────────────────────────────────────────
# SEARCH RESULTS DISPLAY
# ────────────────────────────────────────────────
st.markdown("### 🔎 Search BMW Experts on GitHub")

if st.button("Search & Rank Experts"):
    with st.spinner("Fetching BMW-affiliated profiles and computing skill scores..."):
        results = search_github_bmw_profiles(per_page=10, max_pages=2, pdf_text=pdf_text)

    if results:
        st.success(f"✅ Found {len(results)} BMW-related profiles. Showing top 3 with radar charts:")
        for i, r in enumerate(results[:3], start=1):
            st.markdown(f"### 🏆 #{i}: [{r['name'] or r['username']}]({r['url']})")
            st.markdown(f"💼 **Company:** {r['company']}")
            st.markdown(f"📍 **Location:** {r['location'] or 'Unknown'}")
            st.markdown(f"💬 **Bio:** _{r['bio']}_")
            st.markdown(f"🔢 **Skill Score:** `{r['skill_score']}`")
            st.markdown("🧭 **Skill Radar:**")
            plot_skill_radar(r["skills_found"], r["name"] or r["username"])
            st.markdown("---")

        st.session_state["results"] = results[:5]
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