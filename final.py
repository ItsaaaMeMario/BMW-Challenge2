import streamlit as st
import time
import fitz  # PyMuPDF
import requests
import json
from openai import OpenAI

# ────────────────────────────────────────────────
# STREAMLIT PAGE CONFIG
# ────────────────────────────────────────────────
st.set_page_config(page_title="BMW Chatbot", page_icon="🚗", layout="wide")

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
    .stApp {
        background: linear-gradient(135deg, #000000, #1c1c1c);
    }
    .main-title {
        text-align: center;
        color: #00ADEF;
        font-size: 42px;
        font-weight: 700;
        margin-bottom: -10px;
    }
    .sub-title {
        text-align: center;
        color: #ddd;
        font-size: 18px;
        margin-bottom: 30px;
    }
    .chat-bubble {
        padding: 10px 16px;
        border-radius: 20px;
        margin: 6px 0;
        display: inline-block;
        max-width: 80%;
        animation: fadeIn 0.5s ease;
    }
    .user-bubble {
        background-color: #00ADEF;
        color: white;
        text-align: right;
        float: right;
        clear: both;
    }
    .bot-bubble {
        background-color: #333;
        color: white;
        text-align: left;
        float: left;
        clear: both;
    }
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0px); }
    }
    .pdf-box {
        background-color: #111;
        border-radius: 15px;
        padding: 20px;
        margin-bottom: 20px;
    }
    </style>
""", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# HEADER
# ────────────────────────────────────────────────
st.markdown("<h1 class='main-title'>BMW Chatbot 🚗</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-title'>Your digital BMW assistant — now with AI, PDF understanding, and GitHub BMW profile search.</p>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# API KEY INPUT
# ────────────────────────────────────────────────
with st.expander("🔐 Enter your OpenAI API key to enable AI mode"):
    api_key = st.text_input("Enter your OpenAI API key:", type="password")
    if api_key:
        st.success("✅ API key loaded successfully!")

client = OpenAI(api_key=api_key) if api_key else None

# ────────────────────────────────────────────────
# PDF UPLOAD
# ────────────────────────────────────────────────
st.markdown("<div class='pdf-box'>", unsafe_allow_html=True)
uploaded_file = st.file_uploader("📄 Upload a BMW brochure, manual, or report (PDF)", type=["pdf"])

pdf_text = ""
if uploaded_file:
    st.success(f"✅ Uploaded: {uploaded_file.name}")
    doc = fitz.open(stream=uploaded_file.read(), filetype="pdf")
    for page in doc:
        pdf_text += page.get_text("text")
    st.info("📘 PDF content successfully extracted. You can now ask about it!")
st.markdown("</div>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# BACKEND FUNCTION — SEARCH GITHUB
# ────────────────────────────────────────────────
def search_github_bmw_profiles(per_page=10, max_pages=1):
    """Searches GitHub for users mentioning BMW in bio/company."""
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
        data = response.json()
        users = data.get('items', [])
        for user in users:
            user_url = f"{base_url}/users/{user['login']}"
            ures = requests.get(user_url, headers=headers)
            if ures.status_code == 200:
                details = ures.json()
                bio = details.get('bio') or 'No bio'
                company = details.get('company') or 'No company'
                if 'BMW' in bio.upper() or 'BMW' in company.upper():
                    profile = {
                        'username': details.get('login', ''),
                        'name': details.get('name', ''),
                        'url': details.get('html_url', ''),
                        'bio': bio,
                        'company': company,
                        'location': details.get('location', ''),
                        'email': details.get('email', '')
                    }
                    all_users.append(profile)
        if not users:
            break
    return all_users

# ────────────────────────────────────────────────
# GITHUB SEARCH SECTION
# ────────────────────────────────────────────────
st.markdown("### 🔎 GitHub BMW Profile Search")
with st.expander("Search GitHub for public BMW-related developer profiles"):
    if st.button("Search GitHub for BMW profiles"):
        with st.spinner("Searching GitHub..."):
            results = search_github_bmw_profiles(per_page=10, max_pages=2)
        if results:
            st.success(f"✅ Found {len(results)} BMW-related profiles!")
            for r in results:
                st.markdown(f"**[{r['name'] or r['username']}]({r['url']})** — {r['company']}")
                st.markdown(f"🧭 *{r['location'] or 'Location unknown'}*")
                st.markdown(f"💬 _{r['bio']}_")
                st.markdown("---")
        else:
            st.warning("No BMW mentions found on GitHub in current search window.")

# ────────────────────────────────────────────────
# CHAT STATE
# ────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": (
            "You are an expert BMW assistant. You answer questions about BMW cars, "
            "technologies, uploaded documents, and GitHub BMW-related findings."
        )}
    ]

# ────────────────────────────────────────────────
# DISPLAY CHAT HISTORY
# ────────────────────────────────────────────────
for msg in st.session_state.messages[1:]:
    role_class = "user-bubble" if msg["role"] == "user" else "bot-bubble"
    st.markdown(f"<div class='chat-bubble {role_class}'>{msg['content']}</div>", unsafe_allow_html=True)

# ────────────────────────────────────────────────
# CHAT INPUT + RESPONSE
# ────────────────────────────────────────────────
if user_input := st.chat_input("Ask about BMW cars, PDFs, or GitHub results..."):
    st.session_state.messages.append({"role": "user", "content": user_input})
    st.markdown(f"<div class='chat-bubble user-bubble'>{user_input}</div>", unsafe_allow_html=True)

    with st.spinner("BMW Assistant is thinking..."):
        context = ""
        if pdf_text:
            context += f"\nBMW PDF reference:\n{pdf_text[:4000]}"
        if 'results' in locals() and results:
            context += f"\nGitHub BMW Profiles:\n{json.dumps(results[:5], indent=2)}"

        conversation = st.session_state.messages.copy()
        if context:
            conversation.append({"role": "system", "content": context})

        if not client:
            reply = "🔒 Please enter your OpenAI API key above to activate AI mode."
        else:
            try:
                response = client.chat.completions.create(
                    model="gpt-4o-mini",  # upgrade to gpt-5 when available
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
st.markdown("<p style='text-align:center; color:gray;'>💙 Built with GPT, Streamlit, & GitHub API | BMW AI Chatbot</p>", unsafe_allow_html=True)
 