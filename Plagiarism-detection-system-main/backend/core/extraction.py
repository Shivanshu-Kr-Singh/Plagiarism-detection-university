import os
import re
import fitz  # PyMuPDF
from docx import Document

# -----------------------------
# TEXT CLEANING
# -----------------------------

def clean_text(text):
    """Lowercases, removes special chars, and normalizes whitespace."""
    text = text.lower()
    # Keep only alphanumeric and basic spaces
    text = re.sub(r'[^\w\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

# -----------------------------
# SPECIFIC EXTRACTORS
# -----------------------------

def extract_pdf(file_path):
    try:
        text = ""
        doc = fitz.open(file_path)
        for page in doc:
            text += page.get_text() + "\n"
        doc.close()
        return clean_text(text)
    except Exception as e:
        return f"Error extracting PDF: {str(e)}"

def extract_docx(file_path):
    try:
        doc = Document(file_path)
        text = "\n".join([para.text for para in doc.paragraphs])
        return clean_text(text)
    except Exception as e:
        return f"Error extracting DOCX: {str(e)}"

def extract_txt(file_path):
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return clean_text(f.read())
    except Exception as e:
        return f"Error reading TXT: {str(e)}"

def extract_code_raw(file_path):
    """Extracts code without cleaning it yet (cleaning happens in preprocessing)."""
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as e:
        return f"Error reading Code file: {str(e)}"

# -----------------------------
# MASTER EXTRACTION FUNCTION
# -----------------------------

def extract_file(file_path):
    """
    Main entry point. Returns a dictionary with content and type.
    """
    ext = os.path.splitext(file_path)[1].lower()
    
    text_extensions = [".pdf", ".docx", ".txt"]
    code_extensions = [".py", ".cpp", ".c", ".java", ".js", ".ts", ".go", ".rs"]

    if ext == ".pdf":
        content = extract_pdf(file_path)
        file_type = "text"
    elif ext == ".docx":
        content = extract_docx(file_path)
        file_type = "text"
    elif ext == ".txt":
        content = extract_txt(file_path)
        file_type = "text"
    elif ext in code_extensions:
        content = extract_code_raw(file_path)
        file_type = "code"
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    return {
        "type": file_type,
        "extension": ext,
        "content": content
    }

if __name__ == "__main__":
    # Test logic
    sample_file = "test.py" # Ensure this file exists in your directory to test
    if os.path.exists(sample_file):
        print(extract_file(sample_file))