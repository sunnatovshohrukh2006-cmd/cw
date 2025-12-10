# app.py
import streamlit as st
import json
import os
from datetime import datetime

# ---------- Config ----------
QUESTIONS_FILE = "questions.json"   # your existing file
OUTPUT_FOLDER = "results"           # where results will be saved
st.set_page_config(page_title="Psychological State Survey", layout="centered")

# ---------- Helper functions (adapted from your survey.py) ----------
def validate_name(name):
    allowed = "-' "
    if not name or not name.strip():
        return False
    for ch in name:
        if not (ch.isalpha() or ch in allowed):
            return False
    return True

def validate_student_id(sid):
    return sid.isdigit()

def validate_dob(dob):
    # expected YYYY-MM-DD
    try:
        parts = dob.split("-")
        if len(parts) != 3:
            return False
        y, m, d = map(int, parts)
        if y < 1900 or y > 2025:    # adjust the upper bound if needed
            return False
        if m < 1 or m > 12:
            return False
        if d < 1 or d > 31:
            return False
        return True
    except Exception:
        return False

def load_questions(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        st.error(f"Failed to load questions.json: {e}")
        return []

def interpret_score(total):
    # Same interpretation ranges you used; adjust to your validated cutoffs if needed
    if total <= 10:
        return "Very Stable Emotional State"
    if total <= 20:
        return "Mild Emotional Tension"
    if total <= 35:
        return "Noticeable Stress or Anxiety"
    if total <= 50:
        return "Moderate Psychological Strain"
    if total <= 65:
        return "High Distress – Support Recommended"
    if total <= 75:
        return "Severe Emotional Dysregulation"
    return "Critical Psychological State"

def ensure_output_folder(folder):
    if not os.path.exists(folder):
        os.makedirs(folder, exist_ok=True)

# ---------- Load questions ----------
st.title("Psychological State Survey (Web)")
st.markdown("Please complete the survey. Required fields are validated before submission.")

# allow user to upload an alternate questions.json or use file on disk
st.sidebar.header("Data & settings")
uploaded = st.sidebar.file_uploader("Upload questions.json (optional)", type="json")
use_local = st.sidebar.checkbox("Use local questions.json (if present)", value=True)

questions = []
if uploaded is not None:
    try:
        questions = json.load(uploaded)
    except Exception as e:
        st.sidebar.error(f"Cannot parse uploaded JSON: {e}")
elif use_local and os.path.exists(QUESTIONS_FILE):
    questions = load_questions(QUESTIONS_FILE)
else:
    st.warning("No questions.json loaded. Upload one in the sidebar or place questions.json in the app folder.")
    st.stop()

if not isinstance(questions, list) or len(questions) == 0:
    st.error("questions.json must be a non-empty JSON array of question objects.")
    st.stop()

st.sidebar.write(f"Loaded {len(questions)} questions.")

# ---------- Participant metadata ----------
st.sidebar.header("Participant information")
name = st.sidebar.text_input("Surname and given name")
dob = st.sidebar.text_input("Date of birth (YYYY-MM-DD)")
sid = st.sidebar.text_input("Student ID (digits only)")

# ---------- Generate survey form ----------
if "answers" not in st.session_state:
    st.session_state.answers = {}

with st.form("survey"):
    st.header("Answer the questions")
    st.info("Choose the option that best describes your experience for each item.")

    for q in questions:
        # Expecting each question in questions.json to have an "id", "text", and "options"
        # options should be a list like: [["A","Not at all",0], ["B","Sometimes",1], ...]
        qid = str(q.get("id", "")) or str(q.get("name", "")) or f"q{questions.index(q)+1}"
        qtext = q.get("text", f"Question {qid}")
        opts = q.get("options", [])
        # Build labels like "A) Not at all"
        labels = [f"{opt[0]}) {opt[1]}" for opt in opts]
        # If user previously answered (session state), preserve selection index
        prior = st.session_state.answers.get(qid)
        idx = labels.index(prior) if prior in labels else 0
        choice = st.radio(qtext, labels, index=idx, key=f"radio_{qid}")
        st.session_state.answers[qid] = choice

    submit = st.form_submit_button("Submit survey")

# ---------- On submit ----------
if submit:
    errors = []
    if not validate_name(name):
        errors.append("Invalid name. Use letters, spaces, dash or apostrophe only.")
    if not validate_dob(dob):
        errors.append("Invalid DOB. Use format YYYY-MM-DD.")
    if not validate_student_id(sid):
        errors.append("Invalid Student ID. Use digits only.")

    # check all answers present
    unanswered = [q for q in questions if not st.session_state.answers.get(str(q.get("id","")))]
    if unanswered:
        errors.append(f"{len(unanswered)} question(s) unanswered.")

    if errors:
        st.error("Please fix the following before submitting:")
        for e in errors:
            st.write("-", e)
    else:
        # compute score
        total = 0
        answers_out = []
        for q in questions:
            qid = str(q.get("id", "")) or str(q.get("name", ""))
            selected_label = st.session_state.answers[qid]  # "A) Not at all"
            # find corresponding numeric score from options
            score = 0
            found = False
            for opt in q.get("options", []):
                label = f"{opt[0]}) {opt[1]}"
                if label == selected_label:
                    score = opt[2]
                    found = True
                    break
            if not found:
                # try using the leading letter if formatting differs
                letter = selected_label.split(")")[0].strip()
                for opt in q.get("options", []):
                    if opt[0] == letter:
                        score = opt[2]
                        found = True
                        break
            total += score
            answers_out.append({"id": qid, "text": q.get("text"), "choice": selected_label, "score": score})

        interpretation = interpret_score(total)
        st.success("Survey submitted.")
        st.markdown("### Results")
        st.write("**Name:**", name)
        st.write("**DOB:**", dob)
        st.write("**Student ID:**", sid)
        st.write("**Total score:**", total)
        st.write("**Interpretation:**", interpretation)

        # save result JSON and offer download
        ensure_output_folder(OUTPUT_FOLDER)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_filename = f"{OUTPUT_FOLDER}/result_{sid or 'anon'}_{timestamp}.json"
        out_record = {
            "name": name,
            "dob": dob,
            "student_id": sid,
            "total_score": total,
            "interpretation": interpretation,
            "answers": answers_out,
            "timestamp": timestamp
        }
        with open(out_filename, "w", encoding="utf-8") as fo:
            json.dump(out_record, fo, ensure_ascii=False, indent=2)

        st.write(f"Results saved to `{out_filename}` on the server.")
        st.download_button("Download result (JSON)", data=json.dumps(out_record, indent=2, ensure_ascii=False), file_name=os.path.basename(out_filename), mime="application/json")

# ---------- Developer: preview saved results ----------
st.markdown("---")
if st.checkbox("Show saved results (developer)"):
    if os.path.exists(OUTPUT_FOLDER):
        files = sorted(os.listdir(OUTPUT_FOLDER), reverse=True)
        if files:
            sel = st.selectbox("Select", files)
            with open(os.path.join(OUTPUT_FOLDER, sel), "r", encoding="utf-8") as f:
                st.json(json.load(f))
        else:
            st.write("No saved results yet.")
    else:
        st.write("No saved results yet.")
