# =========================================================
# MealSnap ULTRA — FINAL STABLE BUILD (WINDOWS SAFE)
# =========================================================

import streamlit as st
import sqlite3, hashlib, datetime, os, base64
import requests
import pandas as pd
import matplotlib.pyplot as plt
from ultralytics import YOLO
from PIL import Image
import cv2
from fpdf import FPDF
import speech_recognition as sr
import openai

# =========================================================
# PAGE CONFIG
# =========================================================
st.set_page_config("MealSnap ULTRA", layout="wide")

# =========================================================
# BACKGROUND IMAGE (SAFE)
# =========================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BG_PATH = os.path.join(BASE_DIR, "assets", "bg.png")

def set_bg(path):
    if os.path.exists(path):
        with open(path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode()
        st.markdown(
            f"""
            <style>
            .stApp {{
                background-image: url("data:image/png;base64,{encoded}");
                background-size: cover;
                background-attachment: fixed;
            }}
            </style>
            """,
            unsafe_allow_html=True
        )
    else:
        st.markdown("""
        <style>
        .stApp { background: linear-gradient(135deg,#0f4c81,#1e90ff); }
        </style>
        """, unsafe_allow_html=True)

set_bg(BG_PATH)

# =========================================================
# UI STYLE
# =========================================================
st.markdown("""
<style>
.card {
    background:white;
    padding:24px;
    border-radius:18px;
    box-shadow:0 8px 30px rgba(0,0,0,.15);
    margin-bottom:20px;
}
h1,h2,h3 {color:#0f4c81;font-weight:700;}
</style>
""", unsafe_allow_html=True)

# =========================================================
# DATABASES
# =========================================================
user_db = sqlite3.connect("users.db", check_same_thread=False)
user_db.execute("""
CREATE TABLE IF NOT EXISTS users(
id INTEGER PRIMARY KEY AUTOINCREMENT,
email TEXT UNIQUE,
password TEXT
)
""")

meal_db = sqlite3.connect("meals.db", check_same_thread=False)
meal_db.execute("""
CREATE TABLE IF NOT EXISTS meals(
id INTEGER PRIMARY KEY AUTOINCREMENT,
user TEXT,
calories REAL,
date TEXT
)
""")

# =========================================================
# HELPERS
# =========================================================
def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# =========================================================
# SAFE SPEAK (NO pyttsx3)
# =========================================================
def speak(text):
    st.info(f"🔊 AI says: {text}")

# =========================================================
# USDA NUTRITION (ANY FOOD)
# =========================================================
USDA_API_KEY = "PASTE_YOUR_USDA_API_KEY"

def get_usda_nutrition(food):
    url = "https://api.nal.usda.gov/fdc/v1/foods/search"
    params = {"api_key": USDA_API_KEY, "query": food, "pageSize": 1}

    try:
        r = requests.get(url, params=params, timeout=10).json()
        foods = r.get("foods", [])
        if not foods:
            return None
        nutrients = foods[0].get("foodNutrients", [])
    except:
        return None

    data = {"Calories": 0, "Protein": 0, "Carbs": 0, "Fat": 0}
    for n in nutrients:
        name = n.get("nutrientName", "").lower()
        val = n.get("value", 0)
        if "energy" in name: data["Calories"] = val
        elif "protein" in name: data["Protein"] = val
        elif "carbohydrate" in name: data["Carbs"] = val
        elif "total lipid" in name or "fat" in name: data["Fat"] = val

    return data if data["Calories"] > 0 else None

# =========================================================
# HEALTH BENEFITS
# =========================================================
HEALTH_BENEFITS = {
    "banana": "Good for digestion and rich in potassium.",
    "apple": "Supports heart health and immunity.",
    "egg": "High-quality protein for muscle growth.",
    "milk": "Strengthens bones due to calcium.",
    "rice": "Provides instant energy.",
    "chicken": "Lean protein for muscle repair."
}

# =========================================================
# GPT DIET COACH
# =========================================================
OPENAI_API_KEY = "PASTE_YOUR_OPENAI_KEY"
openai.api_key = OPENAI_API_KEY

def gpt_diet_coach(question, goal, today_cal):
    prompt = f"""
You are a professional diet coach.
Daily calorie goal: {goal}
Calories eaten today: {today_cal}

User question:
{question}

Give safe, motivating advice.
"""
    try:
        res = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role":"user","content":prompt}],
            max_tokens=300
        )
        return res.choices[0].message.content.strip()
    except:
        return "AI service temporarily unavailable."

# =========================================================
# YOLO FOOD MODEL
# =========================================================
@st.cache_resource
def load_food_model():
    return YOLO("models/food_yolo.pt")

food_yolo = load_food_model()

# =========================================================
# SESSION
# =========================================================
if "user" not in st.session_state: st.session_state.user=None
if "goal" not in st.session_state: st.session_state.goal=2000

# =========================================================
# AUTH UI
# =========================================================
def auth_ui():
    st.markdown("<h1>🍽 MealSnap ULTRA</h1>", unsafe_allow_html=True)
    t1,t2 = st.tabs(["Login","Sign Up"])

    with t1:
        e=st.text_input("Email")
        p=st.text_input("Password",type="password")
        if st.button("Login"):
            r=user_db.execute(
                "SELECT password FROM users WHERE email=?", (e,)
            ).fetchone()
            if r and r[0]==hash_pw(p):
                st.session_state.user=e
                st.rerun()
            else:
                st.error("Invalid credentials")

    with t2:
        e=st.text_input("New Email")
        p=st.text_input("New Password",type="password")
        if st.button("Create Account"):
            try:
                user_db.execute("INSERT INTO users VALUES(NULL,?,?)",(e,hash_pw(p)))
                user_db.commit()
                st.success("Account created")
            except:
                st.error("Email already exists")

# =========================================================
# LOGIN GATE
# =========================================================
if not st.session_state.user:
    auth_ui()
    st.stop()

# =========================================================
# SIDEBAR
# =========================================================
menu = st.sidebar.radio(
    "Menu",
    [
        "Dashboard",
        "Manual Nutrition",
        "GPT Diet Coach",
        "Food Detection (YOLO)",
        "Voice Assistant",
        "Calorie Balance",
        "Settings"
    ]
)

if st.sidebar.button("Logout"):
    st.session_state.user=None
    st.rerun()

# =========================================================
# DASHBOARD
# =========================================================
if menu=="Dashboard":
    st.markdown("<div class='card'>",unsafe_allow_html=True)
    st.subheader("Welcome to MealSnap ULTRA")
    st.write(f"🎯 Daily Goal: {st.session_state.goal} kcal")
    st.markdown("</div>",unsafe_allow_html=True)

# =========================================================
# MANUAL NUTRITION + CHARTS
# =========================================================
elif menu=="Manual Nutrition":
    st.markdown("<div class='card'>",unsafe_allow_html=True)
    food=st.text_input("Enter any food")
    if st.button("Analyze"):
        n=get_usda_nutrition(food)
        if not n:
            st.error("Nutrition not found.")
            st.stop()

        c1,c2,c3,c4=st.columns(4)
        c1.metric("Calories",n["Calories"])
        c2.metric("Protein",n["Protein"])
        c3.metric("Carbs",n["Carbs"])
        c4.metric("Fat",n["Fat"])

        meal_db.execute(
            "INSERT INTO meals VALUES(NULL,?,?,?)",
            (st.session_state.user,n["Calories"],datetime.date.today().isoformat())
        )
        meal_db.commit()

        df=pd.DataFrame({
            "Nutrient":["Protein","Carbs","Fat"],
            "Grams":[n["Protein"],n["Carbs"],n["Fat"]]
        })

        fig,ax=plt.subplots()
        ax.bar(df["Nutrient"],df["Grams"])
        st.pyplot(fig)
    st.markdown("</div>",unsafe_allow_html=True)

# =========================================================
# VOICE ASSISTANT (FIXED)
# =========================================================
elif menu=="Voice Assistant":
    st.markdown("<div class='card'>",unsafe_allow_html=True)
    st.subheader("🎤 AI Voice Nutrition Assistant")

    if st.button("Start Voice Assistant"):
        speak("Hello! What food do you want to know about?")
        r = sr.Recognizer()

        try:
            with sr.Microphone() as src:
                audio = r.listen(src, timeout=5)

            food = r.recognize_google(audio).lower()
            st.success(f"You said: {food}")

            n = get_usda_nutrition(food)
            if not n:
                speak("Nutrition data not found.")
                st.stop()

            benefits = HEALTH_BENEFITS.get(
                food, "This food supports a healthy diet."
            )

            response = (
                f"{food.title()} contains about {int(n['Calories'])} calories. "
                f"Health benefit: {benefits}"
            )

            speak(response)
            st.json(n)
            st.write("❤️", benefits)

        except:
            st.error("Could not recognize voice.")

    st.markdown("</div>",unsafe_allow_html=True)

# =========================================================
# FOOD DETECTION
# =========================================================
elif menu=="Food Detection (YOLO)":
    img=st.file_uploader("Upload food image",["jpg","png"])
    if img:
        im=Image.open(img).convert("RGB")
        res=food_yolo(im)
        st.image(res[0].plot(),use_column_width=True)

# =========================================================
# CALORIE BALANCE
# =========================================================
elif menu=="Calorie Balance":
    today=datetime.date.today().isoformat()
    df=pd.read_sql(
        "SELECT calories FROM meals WHERE user=? AND date=?",
        meal_db,params=(st.session_state.user,today)
    )
    eaten=df["calories"].sum() if not df.empty else 0
    st.metric("Consumed",eaten)
    st.metric("Goal",st.session_state.goal)
    st.metric("Remaining",st.session_state.goal-eaten)

# =========================================================
# SETTINGS
# =========================================================
elif menu=="Settings":
    g=st.number_input("Daily Goal",1200,4000,st.session_state.goal)
    if st.button("Save"):
        st.session_state.goal=g

# =========================================================
# FOOTER
# =========================================================
st.markdown("---")
st.caption("MealSnap ULTRA • Final Stable Build")
