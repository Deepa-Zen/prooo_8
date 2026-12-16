#!/usr/bin/env python3
"""Weather Agent: Open-Meteo -> Groq LLM -> Gmail, on a precise daily schedule.
Python 3.9+, standard library only.  Run:  python app.py
"""
import getpass, html, json, logging, os, re, smtplib, ssl, sys, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta
from email.message import EmailMessage

# ------------------------------ SETTINGS (edit these) ------------------------
LATITUDE, LONGITUDE = 11.00555,76.96612
SENDER_EMAIL = ""                            # your Gmail address
RECEIVER_EMAIL = ""                          # who receives the report
SCHEDULE_TIMES = ["07:00:00"]                # 24h local time, several allowed
PREPARE_SECONDS = 90                         # fetch data this early, send on time
GRACE_SECONDS = 600                          # skip a run if later than this
# Secrets: set GROQ_API_KEY and GMAIL_APP_PASSWORD, or type them when asked.

PREFERRED_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
GROQ_URL = "https://api.groq.com/openai/v1"
AGENT = "WeatherAgent/1.0"

logging.basicConfig(filename="agent.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

WMO = {0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog",
       48: "Rime fog", 51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
       56: "Freezing drizzle", 57: "Freezing drizzle", 61: "Light rain", 63: "Rain",
       65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain", 71: "Light snow",
       73: "Snow", 75: "Heavy snow", 77: "Snow grains", 80: "Light showers",
       81: "Showers", 82: "Violent showers", 85: "Snow showers", 86: "Snow showers",
       95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail"}


def say(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}")
    logging.info(msg)


def http_json(url, payload=None, headers=None, retries=3, timeout=30):
    """GET (or POST if payload given) returning JSON, with retry on temporary errors."""
    data = json.dumps(payload).encode() if payload is not None else None
    hdrs = {"User-Agent": AGENT, "Content-Type": "application/json", **(headers or {})}
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return json.load(res)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="ignore")[:300]
            if e.code < 500 and e.code != 429 or attempt == retries:
                raise RuntimeError(f"HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == retries:
                raise RuntimeError(f"Network error: {e}") from None
        time.sleep(2 * attempt)


def secret(name, label):
    if not os.environ.get(name):
        os.environ[name] = getpass.getpass(f"{label} (hidden): ").strip()
    return os.environ[name]


def ask_email(current, label):
    while not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", current):
        current = input(f"{label}: ").strip()
    return current


def setup():
    global SENDER_EMAIL, RECEIVER_EMAIL
    SENDER_EMAIL = ask_email(SENDER_EMAIL, "Your Gmail address")
    RECEIVER_EMAIL = ask_email(RECEIVER_EMAIL, "Receiver email")
    secret("GMAIL_APP_PASSWORD", "Gmail App Password")
    secret("GROQ_API_KEY", "Groq API key")


# ------------------------------ DATA -----------------------------------------
def place_name():
    """Reverse geocode with OpenStreetMap Nominatim (free, no key)."""
    q = urllib.parse.urlencode({"lat": LATITUDE, "lon": LONGITUDE, "format": "jsonv2",
                                "zoom": 16, "accept-language": "en"})
    try:
        r = http_json(f"https://nominatim.openstreetmap.org/reverse?{q}", retries=1)
        return r.get("display_name") or "Unknown place"
    except RuntimeError:
        return "Place name unavailable"


def fetch_weather():
    q = urllib.parse.urlencode({
        "latitude": LATITUDE, "longitude": LONGITUDE, "timezone": "auto",
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                   "precipitation,weather_code,wind_speed_10m,wind_gusts_10m",
        "hourly": "temperature_2m,precipitation_probability,precipitation,"
                  "weather_code,wind_gusts_10m,visibility,uv_index",
        "daily": "temperature_2m_max,temperature_2m_min,sunrise,sunset",
        "forecast_days": 2})
    raw = http_json(f"https://api.open-meteo.com/v1/forecast?{q}")
    c, h, d = raw["current"], raw["hourly"], raw["daily"]
    now_hour = c["time"][:13]
    start = next((i for i, t in enumerate(h["time"]) if t[:13] >= now_hour), 0)
    hours = [{"time": h["time"][i][11:16],
              "temp_c": h["temperature_2m"][i],
              "rain_chance": h["precipitation_probability"][i] or 0,
              "rain_mm": h["precipitation"][i] or 0,
              "sky": WMO.get(h["weather_code"][i], "Unknown"),
              "gust_kmh": h["wind_gusts_10m"][i],
              "visibility_m": h["visibility"][i],
              "uv": h["uv_index"][i]}
             for i in range(start, min(start + 12, len(h["time"])))]
    return {"place": place_name(), "coords": f"{LATITUDE:.6f}, {LONGITUDE:.6f}",
            "observed": c["time"].replace("T", " "), "timezone": raw["timezone"],
            "current": {"sky": WMO.get(c["weather_code"], "Unknown"),
                        "temp_c": c["temperature_2m"], "feels_c": c["apparent_temperature"],
                        "humidity": c["relative_humidity_2m"], "rain_mm": c["precipitation"],
                        "wind_kmh": c["wind_speed_10m"], "gust_kmh": c["wind_gusts_10m"]},
            "today": {"max_c": d["temperature_2m_max"][0], "min_c": d["temperature_2m_min"][0],
                      "sunrise": d["sunrise"][0][11:], "sunset": d["sunset"][0][11:]},
            "next_hours": hours}


# ------------------------------ LLM ------------------------------------------
KEYS = ["summary", "umbrella", "vehicle", "clothing", "health", "best_time", "other"]


def groq_headers():
    return {"Authorization": f"Bearer {secret('GROQ_API_KEY', 'Groq API key')}"}


def live_models():
    """Chat models currently active for your key."""
    res = http_json(f"{GROQ_URL}/models", headers=groq_headers())
    skip = ("whisper", "guard", "tts", "orpheus", "embed")
    return [m["id"] for m in res["data"]
            if m.get("active", True) and not any(s in m["id"] for s in skip)]


def chat(model, messages, **extra):
    body = {"model": model, "messages": messages, "max_completion_tokens": 2000, **extra}
    if model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"
    res = http_json(f"{GROQ_URL}/chat/completions", body, groq_headers(),
                    retries=2, timeout=45)
    return res["choices"][0]["message"]["content"] or ""


def check_models():
    print("\nTesting every chat model available to your key...")
    for model in live_models():
        try:
            t = time.time()
            chat(model, [{"role": "user", "content": "Reply with OK."}])
            print(f"  WORKING  {model}  ({time.time() - t:.1f}s)")
        except Exception as e:
            print(f"  FAILED   {model}  {str(e)[:90]}")
        time.sleep(2)  # stay inside free-tier rate limits


def rule_advice(w):
    """Used only if every LLM model fails, so the mail still goes out."""
    hrs = w["next_hours"]
    rain = max((x["rain_chance"] for x in hrs), default=0)
    wet = rain >= 40 or w["current"]["rain_mm"] > 0
    return {"summary": f"{w['current']['sky']}. Highest rain chance next 12 hours: {rain}%.",
            "umbrella": "Carry an umbrella." if wet else "Umbrella not essential.",
            "vehicle": "Prefer a car; roads may be wet." if wet else "Bike is reasonable.",
            "clothing": "Light clothes; add rain protection if needed." ,
            "health": "Stay hydrated and use sun protection.",
            "best_time": min(hrs, key=lambda x: x["rain_chance"])["time"] if hrs else "-",
            "other": "Automatic rule-based advice (AI was unavailable)."}


def get_advice(w):
    messages = [
        {"role": "system", "content":
            "You are a careful travel-weather advisor. Use ONLY the supplied data; never "
            "invent alerts, traffic or flooding. Decide car versus bike from rain, gusts and "
            "visibility. Reply as JSON with string values for these keys: "
            + ", ".join(KEYS) + ". One or two concise professional sentences each. No emojis."},
        {"role": "user", "content": json.dumps(w)}]
    try:
        active = live_models()
        models = [m for m in PREFERRED_MODELS if m in active]
        models += [m for m in active if m not in models]
    except Exception as e:
        say(f"Could not list models: {e}")
        models = PREFERRED_MODELS
    for model in models[:4]:
        try:
            text = chat(model, messages, response_format={"type": "json_object"})
            data = json.loads(text)
            advice = {k: re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf]", "",
                                str(data[k])).strip() for k in KEYS}
            say(f"Advice generated by {model}")
            return advice, model
        except Exception as e:
            say(f"Model {model} failed: {str(e)[:120]}")
    return rule_advice(w), "rule-based fallback"


# ------------------------------ EMAIL ----------------------------------------
def table(title, rows, head=None):
    cell = "border:1px solid #d9dde3;padding:8px 10px;text-align:left;vertical-align:top;"
    out = f'<h3 style="font-size:15px;color:#3d4a5c;margin:22px 0 8px">{title}</h3>'
    out += '<table style="border-collapse:collapse;width:100%;font-size:13px">'
    if head:
        out += "<tr>" + "".join(f'<th style="{cell}background:#eef1f4">{h}</th>'
                                for h in head) + "</tr>"
    for row in rows:
        out += "<tr>" + "".join(f'<td style="{cell}">{html.escape(str(v))}</td>'
                                for v in row) + "</tr>"
    return out + "</table>"


def build_mail(w, advice, model):
    c, t = w["current"], w["today"]
    now = [("Location", w["place"]), ("Coordinates", w["coords"]),
           ("Data time", f"{w['observed']} ({w['timezone']})"), ("Condition", c["sky"]),
           ("Temperature", f"{c['temp_c']} °C (feels like {c['feels_c']} °C)"),
           ("Today's range", f"{t['min_c']} to {t['max_c']} °C"),
           ("Humidity", f"{c['humidity']}%"), ("Rain now", f"{c['rain_mm']} mm"),
           ("Wind / gusts", f"{c['wind_kmh']} / {c['gust_kmh']} km/h"),
           ("Sunrise / sunset", f"{t['sunrise']} / {t['sunset']}")]
    guide = [(k.replace("_", " ").title(), advice[k]) for k in KEYS]
    hourly = [(x["time"], x["sky"], f"{x['temp_c']} °C", f"{x['rain_chance']}%",
               f"{x['rain_mm']} mm", f"{x['gust_kmh']} km/h", x["uv"])
              for x in w["next_hours"]]
    body = ('<div style="font-family:Arial,sans-serif;color:#2f3640;max-width:720px;margin:auto">'
            '<h2 style="font-size:19px;border-bottom:2px solid #c5ccd6;padding-bottom:8px">'
            'Daily Weather and Travel Briefing</h2>'
            + table("Travel guidance", guide) + table("Current conditions", now)
            + table("Next 12 hours", hourly,
                    ["Time", "Sky", "Temp", "Rain chance", "Rain", "Gusts", "UV"])
            + f'<p style="font-size:11px;color:#7a828e;margin-top:18px">Weather: Open-Meteo.com. '
              f'Place: OpenStreetMap contributors. Advice: {html.escape(model)}.</p></div>')
    plain = "\n".join(f"{k}: {v}" for k, v in guide + now)
    msg = EmailMessage()
    msg["Subject"] = f"Weather and Travel Briefing - {datetime.now():%d %b %Y, %H:%M}"
    msg["From"], msg["To"] = SENDER_EMAIL, RECEIVER_EMAIL
    msg.set_content(plain)
    msg.add_alternative(body, subtype="html")
    return msg


def smtp_session():
    server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30,
                              context=ssl.create_default_context())
    server.login(SENDER_EMAIL,
                 secret("GMAIL_APP_PASSWORD", "Gmail App Password").replace(" ", ""))
    return server


def send_mail(msg):
    for attempt in range(1, 4):
        try:
            with smtp_session() as s:
                s.send_message(msg)
            return say(f"Mail sent to {RECEIVER_EMAIL}")
        except smtplib.SMTPAuthenticationError:
            raise RuntimeError("Gmail login rejected. Use a 16-character App Password.")
        except (smtplib.SMTPException, OSError) as e:
            say(f"Send attempt {attempt} failed: {e}")
            if attempt == 3:
                raise
            time.sleep(5 * attempt)


def prepare():
    say("Fetching weather...")
    w = fetch_weather()
    say(f"{w['place'][:70]} | {w['current']['sky']}, {w['current']['temp_c']} °C")
    say("Asking Groq for advice...")
    advice, model = get_advice(w)
    return w, advice, model


# ------------------------------ SCHEDULER ------------------------------------
def parse_times(text):
    times = set()
    for part in text.split(","):
        part = part.strip()
        fmt = "%H:%M:%S" if part.count(":") == 2 else "%H:%M"
        times.add(datetime.strptime(part, fmt).time())
    return sorted(times)


def next_run(times, after):
    days = (after.date(), after.date() + timedelta(days=1))
    return min(dt for d in days for t in times
               if (dt := datetime.combine(d, t)) > after)


def wait_until(target, label):
    """Wall-clock wait: short sleeps avoid drift and recover after system sleep."""
    while (left := target.timestamp() - time.time()) > 0:
        h, rem = divmod(int(left), 3600)
        print(f"\r  {label} in {h:02d}:{rem // 60:02d}:{rem % 60:02d}   ", end="", flush=True)
        time.sleep(left % 1 or 1 if left > 1 else left)
    print("\r" + " " * 60 + "\r", end="")


def run_schedule():
    default = ",".join(SCHEDULE_TIMES)
    while True:
        try:
            times = parse_times(input(f"Send times HH:MM[:SS], comma separated [{default}]: ")
                                or default)
            break
        except ValueError:
            print("Invalid time. Example: 07:00,17:30:15")
    with smtp_session():
        say("Gmail login OK")
    say("Scheduler started. Keep this window open. Ctrl+C returns to the menu.")
    after = datetime.now()
    while True:
        target = next_run(times, after)
        after = target
        say(f"Next mail: {target:%d %b %Y %H:%M:%S}")
        wait_until(target - timedelta(seconds=PREPARE_SECONDS), "Preparing")
        if time.time() - target.timestamp() > GRACE_SECONDS:
            say("Run missed (computer asleep?). Skipping.")
            after = datetime.now()
            continue
        try:
            report = prepare()
            wait_until(target, "Sending")
            send_mail(build_mail(*report))
            say(f"Delay from schedule: {time.time() - target.timestamp():.1f}s")
        except Exception as e:
            say(f"Run failed: {e}")
            logging.exception("Scheduled run failed")


# ------------------------------ MENU -----------------------------------------
def preview():
    w, advice, _ = prepare()
    print(f"\n{w['place']}\n" + "-" * 60)
    for k in KEYS:
        print(f"{k.replace('_', ' ').title():<11}: {advice[k]}")


def test_gmail():
    with smtp_session():
        say("Gmail login OK")


def main():
    print("\nWEATHER AGENT")
    print(f"Location: {LATITUDE}, {LONGITUDE}\n")
    setup()
    actions = {"1": ("Preview report (no mail)", preview),
               "2": ("Send report now", lambda: send_mail(build_mail(*prepare()))),
               "3": ("Start scheduler", run_schedule),
               "4": ("Check Groq models", check_models),
               "5": ("Test Gmail login", test_gmail)}
    while True:
        print("\n" + "\n".join(f"  {k}. {v[0]}" for k, v in actions.items()) + "\n  0. Exit")
        choice = input("Choose: ").strip()
        if choice == "0":
            return
        if choice not in actions:
            print("Please choose a number from the list.")
            continue
        try:
            actions[choice][1]()
        except KeyboardInterrupt:
            print("\nStopped.")
        except Exception as e:
            say(f"Error: {e}")
            logging.exception("Menu action failed")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nGoodbye.")