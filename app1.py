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
# PAGE CONFIG
# ────────────────────────────────────────────────
st.set_page_config(page_title="BMW Expert Findr", page_icon="🚗", layout="wide")

# ────────────────────────────────────────────────
# BMW THEME STYLING
# ────────────────────────────────────────────────
st.markdown("""
    <style>
    /* GLOBAL STYLES */
    body, .stApp {
        background: radial-gradient(circle at top left, #0a0a0a 0%, #000000 70%);
        color: #f5f5f5;
        font-family: 'Poppins', sans-serif;
    }

    /* TITLES */
    .main-title {
        text-align: center;
        color: #00ADEF;
        font-size: 46px;
        font-weight: 800;
        letter-spacing: 1px;
        margin-top: -10px;
    }
    .sub-title {
        text-align: center;
        color: #aaa;
        font-size: 18px;
        margin-bottom: 40px;
    }

    /* SECTION BOX */
    .section-box {
        background-color: #101010;
        border: 1px solid #1f1f1f;
        border-radius: 20px;
        padding: 25px 35px;
        margin-bottom: 25px;
        box-shadow: 0 0 25px rgba(0,173,239,0.05);
        transition: all 0.3s ease;
    }
    .section-box:hover {
        box-shadow: 0 0 30px rgba(0,173,239,0.15);
    }

    /* CHAT BUBBLES */
    .chat-bubble {
        padding: 12px 18px;
        border-radius: 20px;
        margin: 6px 0;
        max-width: 75%;
        display: inline-block;
        line-height: 1.4;
        font-size: 15px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.2);
    }
    .user-bubble {
        background-color: #00ADEF;
        color: white;
        float: right;
        clear: both;
        border-top-right-radius: 4px;
    }
    .bot-bubble {
        background-color: #1c1c1c;
        color: #f1f1f1;
        float: left;
        clear: both;
        border-top-left-radius: 4px;
    }

    /* CHAT CONTAINER */
    .chat-container {
        max-height: 450px;
        overflow-y: auto;
        padding: 15px;
        background: #0e0e0e;
        border-radius: 20px;
        border: 1px solid #1c1c1c;
        margin-bottom: 20px;
    }

    /* BUTTONS */
    .stButton>button {
        background: linear-gradient(90deg, #00ADEF, #0066B1);
        color: white;
        border-radius: 12px;
        font-weight: 600;
        padding: 0.6rem 1.2rem;
        transition: all 0.3s ease;
        border: none;
    }
    .stButton>button:hover {
        background: linear-gradient(90deg, #0066B1, #00ADEF);
        transform: scale(1.03);
    }

    /* FILE UPLOADER */
    div[data-testid="stFileUploader"] > label {
        color: #00ADEF !important;
        font-weight: 600 !important;
    }

    footer { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# SIDEBAR BRANDING
# ────────────────────────────────────────────────
st.sidebar.image("https://upload.wikimedia.org/wikipedia/commons/4/44/BMW.svg", width=120)
st.sidebar.markdown("### 🧠 BMW Expert Finder")
st.sidebar.markdown("Use AI to analyze Intranet, GitHub bios, and BMW PDFs, Orcid and to discover aligned engineers.")
st.sidebar.markdown("---")

# ────────────────────────────────────────────────
# HEADER
# ────────────────────────────────────────────────
st.markdown("<h1 class='main-title'>BMW Expert Findr 🚗</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-title'>AI-powered search engine for BMW-affiliated experts using GitHub data & technical documents.</p>", unsafe_allow_html=True)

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
st.markdown("<div class='section-box'>", unsafe_allow_html=True)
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
WEIGHTS = {"bio": 2, "pdf": 3, "bmw_affiliation": 5}

def calculate_skill_score(profile, pdf_text):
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
# PLOT SKILL CHARTS
# ────────────────────────────────────────────────
def plot_skill_charts(skills_dict, expert_name):
    if not skills_dict:
        st.warning(f"⚠️ No skills found for {expert_name}.")
        return
    skills = list(skills_dict.keys())
    values = list(skills_dict.values())
    if not values or all(v == 0 for v in values):
        st.warning(f"⚠️ No valid skill values for {expert_name}.")
        return
    N = len(skills)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    values += values[:1]
    angles += angles[:1]
    fig = plt.figure(figsize=(14, 6), facecolor="#0f0f0f")
    ax1 = plt.subplot(1, 2, 1, polar=True)
    ax2 = plt.subplot(1, 2, 2)
    ax1.set_facecolor("#1c1c1c")
    ax1.fill(angles, values, color="#00ADEF", alpha=0.3)
    ax1.plot(angles, values, color="#00ADEF", linewidth=2.5)
    ax1.set_xticks(angles[:-1])
    ax1.set_xticklabels([s.title() for s in skills], color='white', size=10)
    ax1.set_yticklabels([])
    ax1.set_title(f"{expert_name} — Skill Radar", color="#00ADEF", size=14, pad=20)
    ax1.grid(color="gray", linestyle="dashed", linewidth=0.5, alpha=0.5)
    ax2.set_facecolor("#1c1c1c")
    bars = ax2.barh(skills, values[:-1], color="#00ADEF", alpha=0.8)
    ax2.set_title("Skill Strength Comparison", color="white", size=13, pad=10)
    ax2.tick_params(colors="white")
    for bar, val in zip(bars, values[:-1]):
        ax2.text(val + 0.2, bar.get_y() + bar.get_height()/2, f"{int(val)}", va='center', color='white', size=9)
    st.pyplot(fig)

# ────────────────────────────────────────────────
# GITHUB SEARCH + RESULTS
# ────────────────────────────────────────────────
st.markdown("<div class='section-box'>", unsafe_allow_html=True)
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
st.markdown("</div>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# CHAT SECTION
# ────────────────────────────────────────────────
st.markdown("<div class='section-box'>", unsafe_allow_html=True)
st.markdown("### 💬 BMW Expert Chat Assistant")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": (
            "You are an expert BMW assistant that helps find skilled employees, "
            "analyze PDFs, and summarize GitHub developer data."
        )}
    ]

st.markdown("<div class='chat-container'>", unsafe_allow_html=True)
for msg in st.session_state.messages[1:]:
    role_class = "user-bubble" if msg["role"] == "user" else "bot-bubble"
    st.markdown(f"<div class='chat-bubble {role_class}'>{msg['content']}</div>", unsafe_allow_html=True)
st.markdown("</div>", unsafe_allow_html=True)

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
st.markdown("</div>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# FOOTER
# ────────────────────────────────────────────────
st.markdown("<br><hr>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center; color:gray;'>⚙️ Powered by Findr | BMW Expert Finder</p>", unsafe_allow_html=True)