import pdfplumber

def extract_text_from_pdf(path):
    text = ""

    try:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        print("PDF Error:", e)
        return None

    if len(text.strip()) < 20:
        return None

    return text

def extract_keywords(text):
    keywords = [
        "python", "machine learning", "deep learning",
        "nlp", "sql", "tensorflow", "pytorch",
        "pandas", "numpy", "scikit-learn"
    ]

    text = text.lower()
    found = []

    for word in keywords:
        if word in text:
            found.append(word)

    return found


def calculate_score(resume_text, job_desc):
    resume_embedding = model.encode(resume_text)
    jd_embedding = model.encode(job_desc)

    score = cosine_similarity(
        [resume_embedding],
        [jd_embedding]
    )[0][0]

    return round(score * 100, 2)
def extract_keywords(text):
    keywords = [
        "python", "machine learning", "deep learning",
        "nlp", "sql", "tensorflow", "pytorch",
        "pandas", "numpy", "scikit-learn"
    ]

    text = text.lower()
    found = []

    for word in keywords:
        if word in text:
            found.append(word)

    return found
