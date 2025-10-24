import streamlit as st
# from openai import OpenAI  # ❌ Commented out since we're not using the API

# --- Streamlit App Configuration ---
st.set_page_config(page_title="BMW Chatbot", page_icon="🚗", layout="centered")

# --- App Header ---
st.title("🚗 BMW Chatbot")
st.markdown("""
Welcome to the **BMW Assistant** — your intelligent companion for everything about BMW cars.  
Ask me about **models, features, service tips, technology, pricing, and more!**
""")

# --- Initialize Chat History ---
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": "You are an expert BMW assistant. Answer clearly and engagingly about BMW vehicles and related topics."}
    ]

# --- Display Chat History ---
for msg in st.session_state.messages[1:]:
    if msg["role"] == "user":
        st.chat_message("user").markdown(msg["content"])
    else:
        st.chat_message("assistant").markdown(msg["content"])

# --- Chat Input Box ---
if user_input := st.chat_input("Ask me anything about BMW..."):
    # Add user message to history
    st.session_state.messages.append({"role": "user", "content": user_input})
    st.chat_message("user").markdown(user_input)

    # --- Generate Assistant Response (mocked version) ---
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # ❌ OpenAI section commented out
            """
            client = OpenAI()
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=st.session_state.messages,
                temperature=0.7
            )
            reply = response.choices[0].message.content
            """

            # ✅ Temporary static or simulated reply
            if "i8" in user_input.lower():
                reply = "The BMW i8 is a plug-in hybrid sports car that blends performance with futuristic design."
            elif "electric" in user_input.lower():
                reply = "BMW's electric lineup includes models like the i4, iX, and i7, all built under the BMW i sub-brand."
            elif "price" in user_input.lower():
                reply = "BMW prices vary by model — for example, the 3 Series starts around $45,000, while the i7 exceeds $100,000."
            else:
                reply = "I’m currently running in demo mode, but normally I’d give detailed BMW insights using AI!"

            st.markdown(reply)

    # Add assistant reply to session state
    st.session_state.messages.append({"role": "assistant", "content": reply})

# --- Footer ---
st.markdown("---")
st.markdown(
    "<p style='text-align:center; color:gray;'>Created with ❤️ for BMW enthusiasts | Demo Mode (No API)</p>",
    unsafe_allow_html=True,
)
