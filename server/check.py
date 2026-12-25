import os, re, json, asyncio, datetime, zoneinfo, requests, websockets
from google.oauth2 import service_account
from google.auth.transport.requests import Request

TEST = os.environ.get("TEST") == "true"
NOW = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Kyiv")).isoformat(timespec="seconds")
KEYS = os.environ["GEMINI_API_KEY"].split()
KEY = KEYS[0]
PROMPT = (f"Today is {NOW[:10]}. Use Google Search to check the latest news: has Vladimir Putin, "
          "President of Russia, died? Rumors, fakes and satire do not count. "
          "Answer with exactly one word: DEAD, ALIVE or UNKNOWN.")

def verdict(text, grounded):
    words = set(re.findall(r"\b(DEAD|ALIVE|UNKNOWN)\b", text.upper()))
    if not grounded: raise RuntimeError("ответ без поиска")
    if words not in ({"DEAD"}, {"ALIVE"}): raise RuntimeError("непонятный ответ: " + text[:80])
    return words == {"DEAD"}

def rest(model):
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": KEY}, timeout=90,
        json={"contents": [{"parts": [{"text": PROMPT}]}], "tools": [{"google_search": {}}]})
    if r.status_code != 200: raise RuntimeError(f"{r.status_code} {r.json().get('error',{}).get('message','')[:150]}")
    c = r.json()["candidates"][0]
    g = c.get("groundingMetadata", {})
    return verdict("".join(p.get("text", "") for p in c["content"]["parts"]), g.get("groundingChunks") or g.get("webSearchQueries"))

async def live(model):
    url = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
    async with websockets.connect(url, additional_headers={"x-goog-api-key": KEY}, max_size=None) as ws:
        await ws.send(json.dumps({"setup": {"model": "models/" + model,
            "generationConfig": {"responseModalities": ["AUDIO"]},
            "outputAudioTranscription": {}, "tools": [{"googleSearch": {}}]}}))
        await ws.recv()
        await ws.send(json.dumps({"realtimeInput": {"text": PROMPT}}))
        text, grounded = "", False
        while True:
            m = json.loads(await asyncio.wait_for(ws.recv(), 60))
            s = m.get("serverContent", {})
            text += s.get("outputTranscription", {}).get("text", "")
            g = s.get("groundingMetadata", {})
            if g.get("groundingChunks") or g.get("webSearchQueries"): grounded = True
            if "executableCode" in json.dumps(s) or "toolCall" in m: grounded = True
            if s.get("turnComplete") and text: return verdict(text, grounded)

def gemini():
    global KEY
    errors = []
    for i, KEY in enumerate(KEYS, 1):
        for model, call in (("gemini-2.5-flash-lite", rest), ("gemini-3.8-live", lambda m: asyncio.run(live(m)))):
            try:
                res = call(model); print(f"::notice::модель {model}, ключ {i}"); return res
            except Exception as e:
                errors.append(f"ключ {i} {model}: {str(e)[:45]}")
    raise RuntimeError("; ".join(errors))

def wikidata():
    r = requests.get("https://www.wikidata.org/wiki/Special:EntityData/Q7747.json",
        headers={"User-Agent": "sdoh-check/1.0 (github actions)"}, timeout=60)
    r.raise_for_status()
    claims = r.json()["entities"]["Q7747"]["claims"]
    return any(c.get("rank") != "deprecated" and c["mainsnak"]["snaktype"] != "novalue" for c in claims.get("P570", []))

def push(topic, title, body):
    info = json.loads(os.environ["FIREBASE_SA"])
    cred = service_account.Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/firebase.messaging"])
    cred.refresh(Request())
    r = requests.post(f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send",
        headers={"Authorization": "Bearer " + cred.token}, timeout=60,
        json={"message": {"topic": topic, "notification": {"title": title, "body": body},
              "android": {"priority": "high", "ttl": "43200s", "notification": {"channel_id": "daily"}}}})
    r.raise_for_status(); print("::notice::пуш отправлен в " + topic)

status = json.load(open("status.json"))
try:
    g, w = gemini(), wikidata()
    status.update(dead=g and w, checked_at=NOW, error=None)
    print(f"::notice::gemini={g} wikidata={w}")
    ok = True
except Exception as e:
    status.update(error=f"{NOW} {e}"[:600]); ok = False
    print("::error::" + str(e).replace("\n", " ")[:900])
json.dump(status, open("status.json", "w"), ensure_ascii=False)
if ok:
    push("test" if TEST else "daily", "Сдох" if status["dead"] else "Не сдох",
         ("ТЕСТ. " if TEST else "") + "Проверено " + NOW[11:16])
else:
    push("test", "Ошибка проверки", status["error"][:200])
    raise SystemExit(1)
