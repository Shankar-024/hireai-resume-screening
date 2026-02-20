from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, login_required, logout_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from config import Config
from models import db, User, Resume
from services.ranking_service import calculate_similarity
from utils import extract_text_from_pdf, calculate_score
from utils import extract_text_from_pdf, extract_keywords
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from werkzeug.utils import secure_filename
import os

model = SentenceTransformer("all-MiniLM-L6-v2")
app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()

    # Create default admin if not exists
    if not User.query.filter_by(username="admin").first():
        from werkzeug.security import generate_password_hash
        admin_user = User(
            username="admin",
            password=generate_password_hash("admin123")
        )
        db.session.add(admin_user)
        db.session.commit()
@app.route("/home")
def home():
    return render_template("home.html")


# ---------------- AUTH ---------------- #

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])

        existing_user = User.query.filter_by(username=username).first()

        if existing_user:
            flash("Username already exists.")
            return redirect(url_for("register"))

        user = User(username=username, password=password)
        db.session.add(user)
        db.session.commit()

        flash("Account created successfully. Please login.")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        print("Username entered:", username)

        user = User.query.filter_by(username=username).first()

        if user:
            print("User found in DB")

        if user and check_password_hash(user.password, password):
            print("Password correct. Logging in...")
            login_user(user)
            return redirect(url_for("dashboard"))
        else:
            print("Login failed")
            flash("Invalid credentials")

    return render_template("login.html")

# ---------------- DASHBOARD ---------------- #

from statistics import mean

@app.route("/dashboard")
@login_required
def dashboard():
    resumes = Resume.query.all()

    scores = [r.score for r in resumes]

    avg_score = round(mean(scores), 2) if scores else 0
    max_score = max(scores) if scores else 0

    return render_template(
        "dashboard.html",
        resumes=resumes,
        avg_score=avg_score,
        max_score=max_score,
        total=len(scores)
    )

# ---------------- ANALYZE ---------------- #
@app.route("/analyze", methods=["POST"])
@login_required
def analyze():

    job_desc = request.form.get("job_desc")
    files = request.files.getlist("resumes")

    resume_texts = []
    filenames = []

    for file in files:
        if file and file.filename.lower().endswith(".pdf"):

            filename = secure_filename(file.filename)
            path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(path)

            text = extract_text_from_pdf(path)

            if text and len(text.strip()) > 10:
                resume_texts.append(text)
                filenames.append(filename)

    if len(resume_texts) == 0:
        return "No valid resumes uploaded."

    print("Encoding resumes:", len(resume_texts))

    try:
        resume_embeddings = model.encode(resume_texts, batch_size=4)
        jd_embedding = model.encode(job_desc)
    except Exception as e:
        print("Embedding Error:", e)
        return "Embedding failed. Check terminal."

    results = []

    for i in range(len(resume_embeddings)):
        score = cosine_similarity(
            [resume_embeddings[i]],
            [jd_embedding]
        )[0][0]

       
        jd_skills = extract_keywords(job_desc)
        resume_skills = extract_keywords(resume_texts[i])

        matched = list(set(jd_skills) & set(resume_skills))
        missing = list(set(jd_skills) - set(resume_skills))

        results.append({
        "name": filenames[i],
        "score": round(score * 100, 2),
        "matched": matched,
        "missing": missing
    })

    results = sorted(results, key=lambda x: x["score"], reverse=True)
    
    return render_template("result.html", results=results)

from authlib.integrations.flask_client import OAuth

oauth = OAuth(app)

google = oauth.register(
    name='google',
    client_id='YOUR_GOOGLE_CLIENT_ID',
    client_secret='YOUR_GOOGLE_SECRET',
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

@app.route('/google-login')
def google_login():
    redirect_uri = url_for('google_callback', _external=True)
    return google.authorize_redirect(redirect_uri)

@app.route('/google-callback')
def google_callback():
    token = google.authorize_access_token()
    user_info = google.parse_id_token(token)
    return redirect('/dashboard')

from twilio.rest import Client
import random

from flask import session
import random

# ---------------- OTP LOGIN ---------------- #

@app.route("/send_otp", methods=["POST"])
def send_otp():

    phone = request.form["otp_user"]

    # Ensure phone format includes country code
    if not phone.startswith("+"):
        return "Phone number must include country code. Example: +919876543210"

    otp = str(random.randint(1000, 9999))
    session["otp"] = otp
    session["phone"] = phone

    try:
        message = client.messages.create(
            body=f"Your Resume AI OTP is {otp}",
            from_=twilio_number,
            to=phone
        )

        print("SMS Sent. SID:", message.sid)

    except Exception as e:
        print("Twilio Error:", e)
        return "Failed to send OTP. Check terminal."

    return """
    <h3>Enter OTP sent to your phone</h3>
    <form method='POST' action='/verify_otp'>
        <input name='entered_otp' placeholder='Enter OTP'>
        <button>Verify</button>
    </form>
    """

@app.route("/verify_otp", methods=["POST"])
def verify_otp():

    entered = request.form["entered_otp"]

    if entered == session.get("otp"):
        session.pop("otp", None)
        return redirect("/dashboard")
    else:
        return "Invalid OTP"


import os

account_sid = os.getenv("TWILIO_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
twilio_number = os.getenv("TWILIO_NUMBER")

client = Client(account_sid, auth_token)

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=False)
