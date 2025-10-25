import streamlit as st
import time
import fitz  # PyMuPDF for PDF parsing
import requests
import json
import matplotlib.pyplot as plt
import numpy as np
from openai import OpenAI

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
        background: linear-gradient(135deg, #000000, #1c1c1c);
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
    doc = fitz.open(stream=uploaded_file.read(), filetype="pdf")
    for page in doc:
        pdf_text += page.get_text("text")
    st.info("📘 PDF content successfully extracted and analyzed.")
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
    """Assign weighted skill score and collect matched skills."""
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
# RADAR CHART FUNCTION
# ────────────────────────────────────────────────
def plot_skill_radar(skills_dict, expert_name):
    """Plot radar chart for an expert's skill strengths."""
    skills = list(skills_dict.keys())
    values = list(skills_dict.values())
    N = len(skills)

    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    values += values[:1]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))
    ax.fill(angles, values, color="#00ADEF", alpha=0.3)
    ax.plot(angles, values, color="#00ADEF", linewidth=2)
    ax.set_yticklabels([])
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(skills, color='white', size=9)
    ax.set_title(f"{expert_name} — Skill Radar", color='white', size=12, pad=20)
    ax.grid(color="gray", linestyle="dotted", linewidth=0.5)
    st.pyplot(fig)

# ────────────────────────────────────────────────
# GITHUB SEARCH
# ────────────────────────────────────────────────
def search_github_bmw_profiles(per_page=10, max_pages=1, pdf_text=""):
    """Search for BMW-affiliated GitHub profiles."""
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

    all_users = sorted(all_users, key=lambda x: x["skill_score"], reverse=True)
    return all_users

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
st.markdown("<p style='text-align:center; color:gray;'>💙 Built with GPT, Streamlit, Matplotlib & GitHub API | BMW Expert Findr</p>", unsafe_allow_html=True)
