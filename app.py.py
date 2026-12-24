

import streamlit as st
import os
import re
import hashlib
import textwrap
import time
from collections import Counter
from pypdf import PdfReader
from dotenv import load_dotenv
from google import genai

# ==================================================
# CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="College Handbook AI",
    page_icon="🎓",
    layout="wide"
)

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")

# ==================================================
# SESSION STATE
# ==================================================

defaults = {
    "menu": "Home",
    "chunks": [],
    "file_hash": "",
    "file_name": "",
    "chat_history": [],
    "last_question": "",
    "last_answer": "",
    "last_sources": []
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ==================================================
# DESIGN AND ANIMATIONS
# ==================================================

st.html("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap');

.stApp {
    background:
        radial-gradient(circle at 10% 10%, #292052, transparent 30%),
        radial-gradient(circle at 90% 80%, #123B50, transparent 35%),
        #101329;
    color: #F5F3FF;
    font-family: Poppins, sans-serif;
}
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#191735,#202B4B);
    border-right: 1px solid #514A7A;
}

section[data-testid="stSidebar"] h1 {
    color: #C4B5FD;
}

section[data-testid="stSidebar"] button {
    background: #292747;
    color: white;
    border: 1px solid #554B83;
    border-radius: 12px;
    transition: 0.3s;
}

section[data-testid="stSidebar"] button:hover {
    background: #6846A5;
    transform: translateX(5px);
}
.stButton button {
    background: linear-gradient(120deg,#7651B5,#287C9C);
    color: white;
    border: none;
    border-radius: 12px;
    font-weight: 700;
    transition: 0.3s;
}

.stButton button:hover {
    transform: translateY(-3px);
    box-shadow: 0 5px 20px #8B5CF6;
}

.stTextInput input {
    background: #202441 !important;
    color: white !important;
    border: 1px solid #8B79C7 !important;
    border-radius: 12px !important;
}

.stTextInput input:focus {
    border-color: #67E8F9 !important;
}
@keyframes float {
    0%,100% {
        transform: translateY(0) rotate(-4deg);
    }
    50% {
        transform: translateY(-22px) rotate(5deg);
    }
}

@keyframes sparkle {
    from {
        opacity: 0.3;
        transform: scale(0.7);
    }
    to {
        opacity: 1;
        transform: scale(1.3);
    }
}
@keyframes glow {
    0%,100% {
        box-shadow: 0 0 10px #8B5CF6;
    }
    50% {
        box-shadow: 0 0 25px #22D3EE;
    }
}

@keyframes appear {
    from {
        opacity: 0;
        transform: translateY(20px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}
.float-word {
    position: absolute;
    font-size: 15px;
    font-weight: 700;
    animation: float 5s ease-in-out infinite;
    white-space: nowrap;
}

.sparkle {
    position: absolute;
    color: #FDE68A;
    animation: sparkle 2s infinite alternate;
}

.hero {
    position: relative;
    overflow: hidden;
    min-height: 390px;
    padding: 65px 20px;
    border-radius: 25px;
    text-align: center;
    background: linear-gradient(135deg,#211A46,#49316C,#16445A);
    border: 1px solid #7865AA;
    animation: glow 5s infinite;
}
.hero-title {
    position: relative;
    z-index: 2;
    color: white;
    font-size: clamp(30px,5vw,52px);
    font-weight: 800;
    text-shadow: 0 0 20px #A78BFA;
}

.hero-subtitle {
    position: relative;
    z-index: 2;
    color: #DCE4FF;
    font-size: 16px;
}

.section-card {
    padding: 24px;
    border-radius: 18px;
    min-height: 155px;
    color: white;
    margin: 12px 0;
    animation: appear 1s ease;
}
.quote-card {
    background: linear-gradient(120deg,#30234F,#243B61);
    padding: 25px;
    border-radius: 20px;
    border: 1px solid #7163A6;
    margin-top: 22px;
    color: white;
}

.upload-hero {
    position: relative;
    overflow: hidden;
    text-align: center;
    padding: 40px 20px;
    border-radius: 22px;
    background: linear-gradient(120deg,#183B58,#413064);
    border: 1px solid #6C78B5;
}

.upload-icon {
    font-size: 65px;
    animation: float 3s infinite ease-in-out;
}

.ask-hero {
position: relative;
    overflow: hidden;
    padding: 35px 20px;
    text-align: center;
    border-radius: 22px;
    background: linear-gradient(120deg,#31234F,#17445B);
    border: 1px solid #7766B0;
}

.answer-card {
    background: linear-gradient(135deg,#1E3852,#30234F);
    padding: 22px;
    border-radius: 18px;
    border: 1px solid #6B73A7;
    margin: 15px 0;
    animation: appear 0.8s ease;
}

.footer {
    text-align: center;
    padding: 25px;
    color: #C4B5FD;
    font-weight: 700;
}
@media (prefers-reduced-motion: reduce) {
    *,*::before,*::after {
        animation: none !important;
        transition: none !important;
    }
}

</style>
""")

# ==================================================
# HELPER FUNCTIONS
# ==================================================

def split_into_chunks(text, size=900, overlap=120):
    chunks = []
    start = 0

    while start < len(text):
        end = start + size
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += size - overlap

    return chunks


STOP_WORDS = {
    "what", "is", "the", "a", "an", "of", "in", "on",
    "to", "for", "and", "are", "was", "were", "be",
    "how", "when", "where", "which", "who", "with",
    "can", "could", "should", "would", "do", "does",
    "did", "tell", "me", "about", "please", "explain"
}


def tokenize(text):

    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    return [
        word for word in words
        if word not in STOP_WORDS
    ]
def search_relevant_chunks(question, chunks, top_k=5):

    query_words = tokenize(question)

    if not query_words:
        return []

    query_counts = Counter(query_words)
    scored = []

    for chunk in chunks:

        words = tokenize(chunk)
        word_counts = Counter(words)

        score = 0

        for word, count in query_counts.items():

            if word in word_counts:
                score += min(word_counts[word], 4) * count

        question_lower = question.lower()
        chunk_lower = chunk.lower()

        important_terms = [
            "attendance",
             "holiday",
            "leave",
            "exam",
            "fees",
            "library",
            "transport",
            "hostel"
        ]

        for term in important_terms:

            if term in question_lower and term in chunk_lower:
                score += 3

        if score > 0:
            scored.append((score, chunk))

    scored.sort(key=lambda x: x[0], reverse=True)

    return [chunk for score, chunk in scored[:top_k]]


# ==================================================
# GEMINI AI
# ==================================================

def is_temporary_api_error(error):
    """
    Return True only for temporary service/rate-limit errors.
    Authentication and invalid-request errors should not be retried.
    """
    message = str(error).lower()

    temporary_codes = ("429", "500", "502", "503", "504")
    temporary_words = (
        "resource_exhausted",
        "service unavailable",
        "temporarily unavailable",
        "high demand",
        "deadline exceeded",
        "internal server error",
        "too many requests",
    )

    return (
        any(code in message for code in temporary_codes)
        or any(word in message for word in temporary_words)
    )


def generate_answer(question, relevant_chunks):

    if not API_KEY:
        return "Gemini API key not found. Please check your .env file."

    if not relevant_chunks:
        return "The answer is not available in the uploaded handbook."

    context = "\n\n".join(relevant_chunks)

    prompt = f"""
You are a College Handbook AI Assistant.

Answer the student's question using ONLY the
information in the handbook context.

IMPORTANT RULES:

1. Understand the exact question.
2. Give a directly related answer.
3. Do not invent facts, rules, dates, or percentages.
4. Do not mix unrelated topics.
5. If the information is missing, say:
   "The answer is not available in the uploaded handbook."
6. Use simple English.
7. Give a clear and helpful answer.
8. If the question asks about rules, list only the rules
   that are actually present in the supplied context.

HANDBOOK CONTEXT:
{context}
STUDENT QUESTION:
{question}

ANSWER:
"""

    # Try the main model first, then a lighter fallback model.
    # Each model gets up to three attempts for temporary errors.
    model_names = [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]

    try:
        client = genai.Client(api_key=API_KEY)
    except Exception as e:
        return f"Could not connect to Gemini. Check your API key and setup. Details: {e}"

    last_error = None

    for model_name in model_names:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )
                
                answer = getattr(response, "text", None)

                if answer and answer.strip():
                    return answer.strip()

                last_error = "Gemini returned an empty response."
                break

            except Exception as e:
                last_error = e

                # Do not retry errors that are not temporary.
                if not is_temporary_api_error(e):
                    return (
                        "Gemini could not process this request. "
                        "Please check that your API key is valid and that "
                        "the selected model is available. "
                        f"Details: {e}"
                    )

                # Exponential backoff: 2 seconds, then 4 seconds.
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
        # If the main model is busy, try the fallback model.
        # A short pause avoids immediately repeating the same burst.
        if model_name != model_names[-1]:
            time.sleep(1)

    return (
        "Gemini is temporarily busy, so it could not generate an answer "
        "right now. Your handbook is still loaded. Please try again in "
        "a little while. (Temporary API error: "
        f"{last_error})"
    )


# ==================================================
# SIDEBAR
# ==================================================

with st.sidebar:

    st.html("""
    <div style="text-align:center;padding:15px;">
        <div style="font-size:50px;">🎓</div>
        <h2 style="color:#C4B5FD;">HANDBOOK AI</h2>
        <p style="color:#BFC8E8;font-size:12px;">
         YOUR SMART COLLEGE COMPANION
        </p>
    </div>
    """)

    st.divider()

    if st.button("🏠 Home", use_container_width=True):
        st.session_state.menu = "Home"
        st.rerun()

    if st.button("📤 Upload PDF", use_container_width=True):
        st.session_state.menu = "Upload PDF"
        st.rerun()

    if st.button("💬 Ask Questions", use_container_width=True):
        st.session_state.menu = "Ask Questions"
        st.rerun()

    if st.button("🕘 Chat History", use_container_width=True):
        st.session_state.menu = "Chat History"
        st.rerun()

    st.divider()
    if st.session_state.chunks:
        st.success("📚 Handbook Loaded")
    else:
        st.info("Upload your handbook to begin.")

# ==================================================
# HOME PAGE
# ==================================================

if st.session_state.menu == "Home":

    st.html("""
    <div class="hero">

        <div class="float-word"
             style="top:10%;left:5%;color:#67E8F9;">
             📚 KNOWLEDGE
        </div>

        <div class="float-word"
             style="top:20%;right:5%;color:#F9A8D4;animation-delay:1s;">
             ✨ DREAM BIG
        </div>

        <div class="float-word"
             style="bottom:15%;left:7%;color:#FDE68A;animation-delay:2s;">
                🧠 THINK
        </div>

        <div class="float-word"
             style="bottom:12%;right:7%;color:#A7F3D0;animation-delay:1.5s;">
             🚀 INNOVATE
        </div>

        <div class="float-word"
             style="top:50%;left:3%;color:#C4B5FD;">
             💡 CREATE
        </div>

        <div class="float-word"
             style="top:55%;right:3%;color:#67E8F9;animation-delay:2s;">
             🎓 LEARN
        </div>

        <div class="sparkle" style="top:30%;left:25%;">✦</div>
        <div class="sparkle" style="top:15%;right:25%;">✧</div>
        <div class="sparkle" style="bottom:15%;left:45%;">✦</div>

        <div class="hero-subtitle">
            YOUR LITTLE SPACE FOR BIG IDEAS
        </div>
        <div class="hero-title">
            HEY, KNOWLEDGE<br>EXPLORER! 👋
        </div>

        <br>

        <div class="hero-subtitle"
             style="font-size:23px;color:#67E8F9;font-weight:800;">
            WELCOME TO YOUR KNOWLEDGE UNIVERSE
        </div>

        <br>

        <div class="hero-subtitle">
            Ask anything. Discover everything.
        </div>

    </div>

    <div class="quote-card">
        <div style="color:#A5B4FC;letter-spacing:3px;font-size:12px;">
            ✦ TODAY'S KNOWLEDGE VIBE
        </div>
        <h2 style="color:#FDE68A;">
            Stay Curious. Keep Growing. 🌱
              </h2>
        <p style="color:#E0E7FF;">
            Your next big idea starts with one small question.
        </p>
    </div>

    <br>

    <h2 style="text-align:center;color:white;">
        ✨ EXPLORE YOUR UNIVERSE
    </h2>
    """)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.html("""
        <div class="section-card"
             style="background:linear-gradient(135deg,#49346B,#7952A5);">
            <h1>📖</h1>
            <h3>DISCOVER</h3>
            <p>Explore your college handbook.</p>
        </div>
        """)
    with col2:
        st.html("""
        <div class="section-card"
             style="background:linear-gradient(135deg,#155B69,#268B9B);">
            <h1>🤖</h1>
            <h3>ASK AI</h3>
            <p>Questions? Let's find answers.</p>
        </div>
        """)

    with col3:
        st.html("""
        <div class="section-card"
             style="background:linear-gradient(135deg,#70405C,#B45B83);">
            <h1>💡</h1>
            <h3>GET INSPIRED</h3>
            <p>Think creatively. Learn daily.</p>
        </div>
        """)

    st.html("""
    <div class="footer">
        🎓 BE CURIOUS • BE CREATIVE • BE YOU 💜
        <br><br>
        LEARN TODAY, LEAD TOMORROW 🚀
    </div>
    """)
    # ==================================================
# UPLOAD PDF PAGE
# ==================================================

elif st.session_state.menu == "Upload PDF":

    st.html("""
    <div class="upload-hero">

        <div class="float-word"
             style="top:12%;left:7%;color:#FDE68A;">
             📚 BOOKS
        </div>

        <div class="float-word"
             style="top:15%;right:7%;color:#F9A8D4;">
             ✨ KNOWLEDGE
        </div>

        <div class="float-word"
             style="bottom:12%;left:8%;color:#A7F3D0;">
             📄 PDF
        </div>

        <div class="float-word"
             style="bottom:12%;right:8%;color:#67E8F9;">
             🚀 UPLOAD
        </div>
         <div class="upload-icon">📚</div>

        <h1 style="color:#A5F3FC;">
            YOUR KNOWLEDGE STARTS HERE!
        </h1>

        <p style="color:#E0E7FF;">
            Upload your college handbook and let AI explore it.
        </p>

        <h4 style="color:#FDE68A;">
            ✦ DROP • UPLOAD • DISCOVER ✦
        </h4>

    </div>
    """)

    st.subheader("📂 Upload Your College Handbook")

    uploaded_file = st.file_uploader(
        "Choose your PDF file",
        type=["pdf"]
    )
    if uploaded_file is not None:

        file_bytes = uploaded_file.getvalue()

        current_hash = hashlib.sha256(
            file_bytes
        ).hexdigest()

        if current_hash != st.session_state.file_hash:

            with st.spinner("✨ Reading your handbook..."):

                try:

                    reader = PdfReader(uploaded_file)

                    full_text = ""

                    for page in reader.pages:
                        full_text += (page.extract_text() or "") + "\n"

                    if not full_text.strip():

                        st.error(
                            "No readable text found in this PDF. "
                            "It may be a scanned document."
                                )

                    else:

                        st.session_state.chunks = split_into_chunks(
                            full_text
                        )

                        st.session_state.file_hash = current_hash
                        st.session_state.file_name = uploaded_file.name

                        st.success("🎉 PDF uploaded successfully!")

                except Exception as e:

                    st.error(f"PDF reading error: {e}")

        if st.session_state.chunks:

            st.html("""
            <div class="answer-card">
                <h2 style="color:#A7F3D0;">
                    🎉 HANDBOOK READY!
                </h2>
                <p>
                  Your AI knowledge assistant is ready
                    to answer your questions.
                </p>
            </div>
            """)

            st.write("📄 **File:**", st.session_state.file_name)
            st.write("📚 **Text sections:**", len(st.session_state.chunks))

            if st.button("💬 START ASKING QUESTIONS"):

                st.session_state.menu = "Ask Questions"
                st.rerun()

    else:

        st.html("""
        <div class="quote-card">
            <h3 style="color:#FDE68A;">💡 QUICK TIP</h3>
            <p>
                Upload a text-based PDF for better results.
                Your handbook will be used as the source for answers.
            </p>
        </div>
        """)

# ==================================================
# ASK QUESTIONS PAGE
# ==================================================

elif st.session_state.menu == "Ask Questions":

    st.html("""
    <div class="ask-hero">

        <div class="float-word"
             style="top:12%;left:5%;color:#67E8F9;">
             🧠 THINK
        </div>

        <div class="float-word"
             style="top:15%;right:5%;color:#F9A8D4;">
             💡 ASK
        </div>

        <div class="float-word"
             style="bottom:12%;left:8%;color:#FDE68A;">
             ✨ EXPLORE
        </div>

        <div class="float-word"
             style="bottom:12%;right:8%;color:#A7F3D0;">
             🚀 LEARN
        </div>
         <div class="upload-icon">🤖</div>

        <h1 style="color:white;">
            ASK YOUR AI COMPANION!
        </h1>

        <p style="color:#DCE4FF;">
            Curious mind? Ask your college handbook anything.
        </p>

    </div>
    """)

    if not st.session_state.chunks:
        st.warning("📚 Please upload your college handbook first.")

        if st.button("📤 GO TO UPLOAD PDF"):

            st.session_state.menu = "Upload PDF"
            st.rerun()

    else:

        st.html("""
        <div style="text-align:center;padding:15px;
                    color:#A5B4FC;font-weight:700;">
            ✦ YOUR QUESTION DESERVES AN ANSWER ✦
        </div>
        """)

        question = st.text_input(
            "💬 Type your question here",
            placeholder="Example: What is the minimum attendance required?"
        )

        if st.button("✨ ASK AI", use_container_width=True):

            if question.strip():

                with st.spinner("🤖 AI is exploring your handbook..."):
                    relevant = search_relevant_chunks(
                        question,
                        st.session_state.chunks
                    )

                    answer = generate_answer(
                        question,
                        relevant
                    )

                    st.session_state.last_question = question
                    st.session_state.last_answer = answer
                    st.session_state.last_sources = relevant

                    st.session_state.chat_history.append({
                        "question": question,
                        "answer": answer
                    })

            else:

                st.warning("Please type your question first.")

        if st.session_state.last_answer:
            st.markdown("### 💬 YOUR QUESTION")
            st.info(st.session_state.last_question)

            st.html("""
            <div class="answer-card">
                <h3 style="color:#67E8F9;">
                    🤖 AI GENERATED ANSWER
                </h3>
            </div>
            """)

            st.write(st.session_state.last_answer)

            with st.expander("📖 View matching handbook passages"):

                if st.session_state.last_sources:

                    for i, source in enumerate(
                        st.session_state.last_sources, 1
                    ):

                        st.markdown(f"**Passage {i}**")
                        st.write(source)
                        st.divider()

                else:

                    st.write("No matching passages were found.")

    st.html("""
    <div class="footer">
        ✨ KEEP ASKING • KEEP LEARNING ✨
    </div>
    """)

# ==================================================
# CHAT HISTORY PAGE
# ==================================================

elif st.session_state.menu == "Chat History":

    st.html("""
    <div class="ask-hero">
        <div class="upload-icon">🕘</div>
        <h1 style="color:white;">YOUR LEARNING JOURNEY</h1>
        <p style="color:#DCE4FF;">
          Every question is a step towards knowledge.
        </p>
    </div>
    """)

    if st.session_state.chat_history:

        for i, item in enumerate(
            reversed(st.session_state.chat_history), 1
        ):

            st.markdown(f"### 💬 QUESTION {i}")
            st.info(item["question"])

            st.markdown("### 🤖 AI ANSWER")
            st.write(item["answer"])

            st.divider()

        if st.button("🗑️ CLEAR CHAT HISTORY"):

            st.session_state.chat_history = []
            st.session_state.last_question = ""
            st.session_state.last_answer = ""
            st.session_state.last_sources = []
            st.rerun()

    else:

        st.info(
            "No questions asked yet. Start your learning journey!"
        )

    st.html("""
    <div class="footer">
        💜 YOUR CURIOSITY IS YOUR SUPERPOWER!
    </div>
    """)
