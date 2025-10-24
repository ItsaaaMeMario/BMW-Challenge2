import streamlit as st
import time
import fitz  # PyMuPDF for PDF reading
from openai import OpenAI

# --- Streamlit Page Config ---
st.set_page_config(page_title="BMW Chatbot", page_icon="🚗", layout="wide")

# --- Custom BMW Styling ---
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

# --- Header ---
st.markdown("<h1 class='main-title'>BMW Chatbot 🚗</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-title'>Your digital BMW assistant — now with AI & PDF understanding.</p>", unsafe_allow_html=True)

# --- API Key Input Section ---
with st.expander("🔐 Enter your OpenAI API key to enable AI mode"):
    api_key = st.text_input("Enter your OpenAI API key:", type="password")
    if api_key:
        st.success("✅ API key loaded successfully!")

# --- Create OpenAI Client ---
client = None
if api_key:
    client = OpenAI(api_key=api_key)
else:
    st.warning("⚠️ Please enter your OpenAI API key above to enable AI responses.")

# --- PDF Upload ---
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

# --- Chat Session State ---
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": (
            "You are an expert BMW assistant. You answer questions about BMW cars, "
            "technologies, and uploaded documents. Provide factual, engaging, and detailed responses."
        )}
    ]

# --- Display Chat History ---
for msg in st.session_state.messages[1:]:
    role_class = "user-bubble" if msg["role"] == "user" else "bot-bubble"
    st.markdown(f"<div class='chat-bubble {role_class}'>{msg['content']}</div>", unsafe_allow_html=True)

# --- Chat Input ---
if user_input := st.chat_input("Ask me about BMW cars or the uploaded PDF..."):
    st.session_state.messages.append({"role": "user", "content": user_input})
    st.markdown(f"<div class='chat-bubble user-bubble'>{user_input}</div>", unsafe_allow_html=True)

    # --- Generate Response ---
    with st.spinner("BMW Assistant is thinking..."):
        context_message = ""
        if pdf_text:
            context_message = f"Use the following BMW document for reference:\n\n{pdf_text[:6000]}"

        # Combine messages
        conversation = st.session_state.messages.copy()
        if context_message:
            conversation.append({"role": "system", "content": context_message})

        # If API key not entered
        if not client:
            reply = "🔒 Please enter your OpenAI API key in the box above to activate AI mode."
        else:
            try:
                response = client.chat.completions.create(
                    model="gpt-4o-mini",  # or gpt-4o / gpt-5 when available
                    messages=conversation,
                    temperature=0.7
                )
                reply = response.choices[0].message.content
            except Exception as e:
                reply = f"⚠️ Sorry, something went wrong: {e}"

        # Typing animation
        placeholder = st.empty()
        typed_text = ""
        for char in reply:
            typed_text += char
            placeholder.markdown(f"<div class='chat-bubble bot-bubble'>{typed_text}</div>", unsafe_allow_html=True)
            time.sleep(0.012)

        st.session_state.messages.append({"role": "assistant", "content": reply})

# --- Footer ---
st.markdown("<br><hr>", unsafe_allow_html=True)
st.markdown(
    "<p style='text-align:center; color:gray;'>💙 Built with GPT & Streamlit | BMW Themed | PDF Smart Mode</p>",
    unsafe_allow_html=True,
)
