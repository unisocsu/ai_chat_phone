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
URL = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/{MODEL}"

SYSTEM = (
    "אתה עוזר קולי בטלפון. ענה בעברית, בקצרה (עד 3 משפטים), "
    "בלי כוכביות, רשימות, כותרות או אימוג'ים."
)


def ask_ai(history):
    r = requests.post(
        URL,
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={
            "messages": [{"role": "system", "content": SYSTEM}] + history,
            "max_tokens": 300,
        },
        timeout=25,
    )
    r.raise_for_status()
    return r.json()["result"]["response"]


def clean(text):
    # ניקוי מרקדאון לצורך הקראה
    text = re.sub(r"[*#_`>\-]+", " ", text)
    return text.strip()[:700]


async def chat(call: Call):
    history = []
    # כל הודעה מושמעת כחלק מפקודת ההקלטה (ימות מקבלת פקודה אחת בכל תשובה)
    say = "שלום. אפשר לשאול כל שאלה. לסיום אמור: סיום."
    while True:
        q = await call.read(
            [("text", say), ("text", "אני מקשיב")],
            mode="stt", val_name="q", lang="he-IL",
        )
        if not q or "סיום" in q:
            break
        history.append({"role": "user", "content": q})
        history = history[-12:]  # שומר רק את ההקשר האחרון
        try:
            a = clean(ask_ai(history))
        except Exception as e:
            print("AI error:", e)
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
