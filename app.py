import streamlit as st
from transformers import pipeline
import pdfplumber
import docx
import re

# Load summarizer model
@st.cache_resource
def load_summarizer():
    return pipeline("summarization", model="facebook/bart-large-cnn")

summarizer = load_summarizer()

# Extract text from PDF
def extract_text_from_pdf(pdf_file):
    text = ""
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + " "
    return text

# Extract text from DOCX
def extract_text_from_docx(docx_file):
    doc = docx.Document(docx_file)
    return " ".join([para.text for para in doc.paragraphs])

# Smarter Resume Detection
def is_resume(text: str) -> bool:
    """
    Detect whether a document looks like a resume.
    Returns True if at least 2 resume-like keywords are found.
    """
    resume_keywords = ["education", "projects", "skills", "certifications", "achievements"]
    count = sum(1 for word in resume_keywords if word.lower() in text.lower())

    # Count "experience" only if another keyword is present
    if "experience" in text.lower() and count > 0:
        count += 1

    return count >= 2

# Split resume into sections
def split_into_sections(text):
    sections = ["Professional Summary", "Summary", "Experience", "Projects",
                "Technical Skills", "Skills", "Education", "Certifications",
                "Achievements", "Workshops", "Trainings"]

    pattern = "|".join([f"({s})" for s in sections])
    chunks = re.split(pattern, text, flags=re.IGNORECASE)

    result = {}
    current = "Summary"
    for chunk in chunks:
        if not chunk or chunk.strip() == "":
            continue
        if any(chunk.lower() == s.lower() for s in sections):
            current = chunk.strip().title()
            result[current] = ""
        else:
            if current not in result:
                result[current] = chunk
            else:
                result[current] += " " + chunk
    return result

# Clean hallucinated links/fillers
def clean_summary(text):
    sentences = text.split(". ")
    cleaned = [s for s in sentences if not any(x in s.lower() for x in ["http", "www", ".com"])]
    return ". ".join(cleaned)

# General document summarization
def general_summary(text):
    words = text.split()
    chunks = [" ".join(words[i:i+700]) for i in range(0, len(words), 700)]
    summaries = []
    for chunk in chunks:
        summary = summarizer(chunk, max_length=80, min_length=40, do_sample=False)
        summaries.append(summary[0]['summary_text'])

    combined = " ".join(summaries)
    final = summarizer(combined, max_length=120, min_length=50, do_sample=False)
    return clean_summary(final[0]['summary_text'])

# Resume summarization
def resume_summary(text):
    sections = split_into_sections(text)
    output = {}
    for section, content in sections.items():
        try:
            summary = summarizer(content, max_length=100, min_length=30, do_sample=False)
            points = [line.strip() for line in summary[0]['summary_text'].split(". ") if line.strip()]
            output[section] = points
        except Exception:
            output[section] = [content.strip()]
    return output

# ---------------- Streamlit UI ----------------
st.title("📑 AI Document Summarizer")
st.write("Upload a **PDF, DOCX, or paste text** to get an automatic summary (resume-aware).")

uploaded_file = st.file_uploader("Upload your file", type=["pdf", "docx"])
input_text = st.text_area("Or paste text here:")

if st.button("Summarize"):
    text = ""
    if uploaded_file is not None:
        if uploaded_file.type == "application/pdf":
            text = extract_text_from_pdf(uploaded_file)
        elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            text = extract_text_from_docx(uploaded_file)
    elif input_text.strip() != "":
        text = input_text.strip()

    if text == "":
        st.warning("Please upload a file or paste text!")
    else:
        st.info("Generating summary... ⏳")

        if is_resume(text):
            st.subheader("📌 Resume Summary")
            sections = resume_summary(text)
            for section, points in sections.items():
                st.markdown(f"**{section}:**")
                for p in points:
                    st.markdown(f"- {p}")
        else:
            st.subheader("📌 Document Summary")
            summary = general_summary(text)
            st.write(summary)
