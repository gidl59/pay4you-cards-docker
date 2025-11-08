
import os
from flask import Flask, render_template, request, redirect, url_for, send_file, session, abort
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv
import qrcode
from io import BytesIO

load_dotenv()

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "changeme")
BASE_URL = os.getenv("BASE_URL", "https://example.com")
APP_SECRET = os.getenv("APP_SECRET", "dev_secret")

app = Flask(__name__)
app.secret_key = APP_SECRET

DB_URL = "sqlite:///data.db"
engine = create_engine(DB_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Agent(Base):
    __tablename__ = "agents"
    id = Column(Integer, primary_key=True)
    slug = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, nullable=True)
    phone_mobile = Column(String, nullable=True)
    phone_office = Column(String, nullable=True)
    email = Column(String, nullable=True)
    website = Column(String, nullable=True)

Base.metadata.create_all(engine)

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return wrapper

@app.get("/")
def home():
    return redirect(url_for("admin_home")) if session.get("admin") else redirect(url_for("login"))

@app.get("/health")
def health():
    return "ok", 200

@app.get("/login")
def login():
    return render_template("login.html", error=None, next=request.args.get("next","/admin"))

@app.post("/login")
def login_post():
    pw = request.form.get("password","")
    nxt = request.form.get("next","/admin")
    if pw == ADMIN_PASSWORD:
        session["admin"] = True
        return redirect(nxt)
    return render_template("login.html", error="Password errata", next=nxt)

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.get("/admin")
@admin_required
def admin_home():
    db = SessionLocal()
    agents = db.query(Agent).order_by(Agent.name).all()
    return render_template("admin_list.html", agents=agents)

@app.get("/admin/new")
@admin_required
def new_agent():
    return render_template("agent_form.html", agent=None)

@app.post("/admin/new")
@admin_required
def create_agent():
    data = {k: request.form.get(k,"").strip() for k in 
            ["slug","name","role","phone_mobile","phone_office","email","website"]}
    if not data["slug"] or not data["name"]:
        return "Slug e Nome sono obbligatori", 400
    db = SessionLocal()
    if db.query(Agent).filter_by(slug=data["slug"]).first():
        return "Slug già esistente. Scegli un altro identificativo.", 400
    ag = Agent(**data)
    db.add(ag)
    db.commit()
    return redirect(url_for("admin_home"))

@app.get("/admin/<slug>/edit")
@admin_required
def edit_agent(slug):
    db = SessionLocal()
    ag = db.query(Agent).filter_by(slug=slug).first()
    if not ag: abort(404)
    return render_template("agent_form.html", agent=ag)

@app.post("/admin/<slug>/edit")
@admin_required
def update_agent(slug):
    db = SessionLocal()
    ag = db.query(Agent).filter_by(slug=slug).first()
    if not ag: abort(404)
    for field in ["slug","name","role","phone_mobile","phone_office","email","website"]:
        setattr(ag, field, request.form.get(field,"").strip())
    db.commit()
    return redirect(url_for("admin_home"))

@app.post("/admin/<slug>/delete")
@admin_required
def delete_agent(slug):
    db = SessionLocal()
    ag = db.query(Agent).filter_by(slug=slug).first()
    if ag:
        db.delete(ag)
        db.commit()
    return redirect(url_for("admin_home"))

@app.get("/<slug>")
def public_card(slug):
    db = SessionLocal()
    ag = db.query(Agent).filter_by(slug=slug).first()
    if not ag: abort(404)
    return render_template("card.html", ag=ag, base_url=BASE_URL)

@app.get("/<slug>.vcf")
def vcard(slug):
    db = SessionLocal()
    ag = db.query(Agent).filter_by(slug=slug).first()
    if not ag: abort(404)
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"FN:{ag.name}",
        f"N:{ag.name};;;;",
    ]
    if ag.role: lines.append(f"TITLE:{ag.role}")
    if ag.phone_mobile: lines.append(f"TEL;TYPE=CELL:{ag.phone_mobile}")
    if ag.phone_office: lines.append(f"TEL;TYPE=WORK:{ag.phone_office}")
    if ag.email: lines.append(f"EMAIL;TYPE=WORK:{ag.email}")
    if ag.website: lines.append(f"URL:{ag.website}")
    lines.append("END:VCARD")
    content = "\r\n".join(lines)
    return app.response_class(content, mimetype="text/vcard")

@app.get("/<slug>/qr.png")
def qr(slug):
    url = f"{BASE_URL}/{slug}"
    qr_img = qrcode.make(url)
    bio = BytesIO()
    qr_img.save(bio, format="PNG")
    bio.seek(0)
    return send_file(bio, mimetype="image/png")

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
