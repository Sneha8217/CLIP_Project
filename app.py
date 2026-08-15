import os
import uuid
import json
import sqlite3
import requests
from datetime import datetime, timezone
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, g
from deep_translator import GoogleTranslator
from gtts import gTTS
from dotenv import load_dotenv

# ---------------- load env ----------------
load_dotenv()  # loads .env from project root

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
RAPIDAPI_HOST = os.getenv("RAPIDAPI_HOST", "swift-ai.p.rapidapi.com")
RAPIDAPI_URL = os.getenv("RAPIDAPI_URL", f"https://{RAPIDAPI_HOST}/chat/completions")
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o-mini")
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "mysecretkey123")

# ---------------- Flask app ----------------
app = Flask(__name__)
app.secret_key = FLASK_SECRET_KEY
history = []  # in-memory history

# ensure static folder exists
os.makedirs(os.path.join(os.getcwd(), "static"), exist_ok=True)


# ---------------- Database helpers (FIXED) ----------------
def get_db():
    if "_database" not in g:
        g._database = sqlite3.connect("users.db")
        g._database.row_factory = sqlite3.Row
    return g._database


@app.teardown_appcontext
def close_connection(exception):
    db = g.pop("_database", None)
    if db is not None:
        db.close()


def authenticate_user(username: str, password: str) -> bool:
    try:
        db = get_db()
        cur = db.execute("SELECT password FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        if not row:
            return False
        return row["password"] == password
    except Exception as e:
        print("DB AUTH ERROR:", e)
        return False


# ---------------- RapidAPI / generate ----------------
def extract_from_choices(resp_json):
    try:
        choices = resp_json.get("choices")
        if isinstance(choices, list) and len(choices) > 0:
            first = choices[0]
            if isinstance(first, dict):
                if "message" in first and isinstance(first["message"], dict):
                    msg = first["message"]
                    if "content" in msg and msg["content"]:
                        return msg["content"]
                    if "text" in msg and msg["text"]:
                        return msg["text"]
                if "content" in first and first["content"]:
                    return first["content"]
                if "text" in first and first["text"]:
                    return first["text"]
    except Exception as e:
        print("EXTRACT CHOICES ERROR:", e)
    return None


def generate_answer(prompt: str) -> str:
    if not RAPIDAPI_KEY:
        return "RapidAPI key not configured. Set RAPIDAPI_KEY in your .env."

    headers = {
        "Content-Type": "application/json",
        "x-rapidapi-host": RAPIDAPI_HOST,
        "x-rapidapi-key": RAPIDAPI_KEY
    }

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "user", "content": prompt}
        ],
    }

    try:
        resp = requests.post(RAPIDAPI_URL, headers=headers, json=payload, timeout=30)
    except Exception as e:
        print("RAPIDAPI REQUEST ERROR:", e)
        return f"RapidAPI request failed: {e}"

    if resp.status_code >= 400:
        print(f"RAPIDAPI HTTP ERROR {resp.status_code} - body: {resp.text}")
        return f"RapidAPI returned HTTP {resp.status_code}. Check server logs."

    text = None
    try:
        j = resp.json()
        text = extract_from_choices(j)
        if not text:
            for key in ("text", "output", "result", "content", "message"):
                if key in j and j[key]:
                    val = j[key]
                    text = json.dumps(val, ensure_ascii=False) if isinstance(val, (dict, list)) else str(val)
                    break
    except ValueError:
        raw = resp.text.strip()
        if raw:
            text = raw
    except Exception as e:
        print("RAPIDAPI JSON PARSE ERROR:", e)

    return text or "RapidAPI returned empty or unknown response format."


# ---------------- Translation ----------------
def translate_text(text: str, target_lang: str) -> str:
    try:
        return GoogleTranslator(source='auto', target=target_lang).translate(text)
    except Exception as e:
        print("TRANSLATE ERROR:", e)
        return text


# ---------------- TTS ----------------
def tts_save(text: str, lang_code: str) -> str:
    filename = f"static/{uuid.uuid4()}.mp3"
    try:
        tts = gTTS(text=text, lang=lang_code)
        tts.save(filename)
        return "/" + filename
    except Exception as e:
        print("TTS SAVE ERROR:", e)
        raise


# ---------------- Routes ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if authenticate_user(username, password):
            session['user'] = username
            return redirect(url_for('index'))
        return render_template('login.html', error="❌ Invalid username or password")
    return render_template('login.html', msg="👋 Please log in")


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/', methods=['GET', 'POST'])
def index():
    if 'user' not in session:
        return redirect(url_for('login'))

    question = None
    question_translated = None
    english_result = None
    translated_result = None
    language = request.form.get('language', 'en') if request.method == 'POST' else 'en'
    error_msg = None

    if request.method == 'POST':
        question = request.form.get('text', '').strip()
        language = request.form.get('language', 'en')
        if not question:
            error_msg = "Please provide a question."
        else:
            try:
                question_translated = translate_text(question, language)
            except:
                question_translated = question

            english_result = generate_answer(question)

            try:
                translated_result = translate_text(english_result, language) if english_result else None
            except:
                translated_result = english_result

            history.append({
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'user': session.get('user'),
                'question': question,
                'translated_q': question_translated,
                'english': english_result,
                'translated': translated_result,
                'language': language
            })

    return render_template('index.html',
                           question=question,
                           question_translated=question_translated,
                           english_result=english_result,
                           translated_result=translated_result,
                           language=language,
                           user=session.get('user'),
                           error_msg=error_msg)


@app.route('/history')
def show_history():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('history.html', history=reversed(history), user=session.get('user'))


@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user' not in session:
        return redirect(url_for('login'))
    msg = None
    if request.method == 'POST':
        msg = "✅ Settings saved successfully!"
    return render_template('settings.html', msg=msg, user=session.get('user'))


@app.route('/speak', methods=['POST'])
def speak():
    data = request.get_json() or {}
    text = data.get('text') or ''
    lang = data.get('lang') or 'en'
    if not text:
        return jsonify({'success': False, 'error': 'No text provided'}), 400
    try:
        file_path = tts_save(text, lang)
        return jsonify({'success': True, 'file': file_path})
    except Exception as e:
        print("TTS ERROR:", e)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/health')
def health():
    return jsonify({
        'status': 'ok',
        'rapidapi_configured': bool(RAPIDAPI_KEY),
        'rapidapi_url': RAPIDAPI_URL,
        'history_count': len(history)
    })


if __name__ == '__main__':
    print("Starting app with:")
    print("RAPIDAPI_URL:", RAPIDAPI_URL)
    print("MODEL:", MODEL_NAME)
    app.run(debug=True, host='0.0.0.0', port=int(os.getenv("PORT", 5000)))
