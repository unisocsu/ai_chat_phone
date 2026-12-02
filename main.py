import base64
import os
import re
import requests
from flask import Flask, request, Response
from yemot_flow import Flow, Call

app = Flask(__name__)
flow = Flow(print_log=True, timeout=300000)

ACCOUNT = os.environ["CF_ACCOUNT_ID"]
TOKEN = os.environ["CF_API_TOKEN"]
MODEL = os.environ.get("CF_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast")
STT_MODEL = os.environ.get("CF_STT_MODEL", "@cf/openai/whisper-large-v3-turbo")
YEMOT_TOKEN = os.environ.get("YEMOT_TOKEN", "")
CF_API_BASE = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run"
YEMOT_API_BASE = "https://www.call2all.co.il/ym/api"

SYSTEM = (
    "אתה עוזר קולי בטלפון. ענה בעברית, בקצרה (עד 3 משפטים), "
    "בלי כוכביות, רשימות, כותרות או אימוג'ים."
)


def ask_ai(history):
    r = requests.post(
        f"{CF_API_BASE}/{MODEL}",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={
            "messages": [{"role": "system", "content": SYSTEM}] + history,
            "max_tokens": 300,
        },
        timeout=45,
    )
    r.raise_for_status()
    data = r.json()
    return data["result"]["response"]


def download_yemot_recording(recording_path):
    """Download the WAV file recorded by Yemot HaMashiach."""
    if not YEMOT_TOKEN:
        raise RuntimeError("Missing YEMOT_TOKEN environment variable")

    path = str(recording_path or "").strip()
    if not path:
        raise ValueError("Yemot did not return a recording path")

    if not path.startswith("ivr2:"):
        path = "ivr2:" + (path if path.startswith("/") else "/" + path)

    r = requests.get(
        f"{YEMOT_API_BASE}/DownloadFile",
        params={"token": YEMOT_TOKEN, "path": path},
        timeout=60,
    )
    r.raise_for_status()
    if not r.content:
        raise ValueError("Yemot returned an empty recording")
    return r.content


def transcribe_hebrew_audio(audio_bytes):
    """Transcribe recorded audio with Cloudflare Workers AI Whisper."""
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
    r = requests.post(
        f"{CF_API_BASE}/{STT_MODEL}",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={
            "audio": audio_b64,
            "task": "transcribe",
            "language": "he",
        },
        timeout=120,
    )
    r.raise_for_status()
    data = r.json()
    result = data.get("result") or {}
    transcript = result.get("text", "").strip()
    if not transcript:
        raise ValueError(f"Whisper returned no transcript: {data}")
    return transcript


def clean(text):
    # ניקוי מרקדאון לצורך הקראה
    text = re.sub(r"[*#_\x60>\\-]+", " ", text)
    return text.strip()[:700]


async def chat(call: Call):
    history = []
    turn = 0
    say = "שלום. אפשר לשאול כל שאלה. לסיום אמור: סיום."
    while True:
        # A unique val_name is required for every recording because yemot-flow
        # returns an already received value when the same name is reused.
        recording_name = f"recording_{turn}"
        recording = await call.read(
            [("text", say), ("text", "לאחר הצליל, דבר בבקשה. לסיום אמור סיום.")],
            mode="record",
            val_name=recording_name,
            max_length=60,
        )
        turn += 1

        try:
            audio = download_yemot_recording(recording)
            q = transcribe_hebrew_audio(audio)
            print("WHISPER TRANSCRIPT:", q)
        except Exception as e:
            print("Transcription error:", repr(e))
            say = "לא הצלחתי להבין את ההקלטה. אנא נסה שוב."
            continue

        if not q or "סיום" in q:
            break

        history.append({"role": "user", "content": q})
        history = history[-12:]  # שומר רק את ההקשר האחרון
        try:
            a = clean(ask_ai(history))
        except Exception as e:
            print("AI error:", repr(e))
            a = "הייתה תקלה, נסה שוב"
        history.append({"role": "assistant", "content": a})
        say = a

    call.play_message([("text", "להתראות")])
    call.hangup()


# רישום אותו handler לכמה וריאציות של שם השלוחה, כדי שיעבוד בכל שלוחה בימות
for _path in ["", "/", "ai"] + [str(i) for i in range(10)] + ["/" + str(i) for i in range(10)]:
    flow.get(_path)(chat)


@app.route("/ai", methods=["GET", "POST"])
def yemot_entry():
    params = request.values.to_dict()
    print("YEMOT PARAMS:", {k: params.get(k) for k in ("ApiCallId", "ApiExtension", "ApiEnterID", "ApiPhone")})
    resp = flow.handle_request(params)
    print("YEMOT RESPONSE:", resp)
    return Response(resp, mimetype="text/plain; charset=utf-8")


@app.route("/")
def health():
    return "ok"
