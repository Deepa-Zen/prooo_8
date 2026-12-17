"""Daily brief: weather + top international and Indian news. Standard library only."""
import json
import getpass
import os
import smtplib
import ssl
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

CITY = os.getenv("CITY") or "Coimbatore"
IST = timezone(timedelta(hours=5, minutes=30))
FEEDS = {
    "International News": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "Indian News": "https://www.thehindu.com/news/national/feeder/default.rss",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as res:
        return res.read()


def weather():
    query = urllib.parse.urlencode({"name": CITY, "count": 1})
    geo = json.loads(fetch(f"https://geocoding-api.open-meteo.com/v1/search?{query}"))
    place = geo["results"][0]
    query = urllib.parse.urlencode({
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
        "forecast_days": 1,
    })
    data = json.loads(fetch(f"https://api.open-meteo.com/v1/forecast?{query}"))
    now, day = data["current"], data["daily"]
    return [
        f"Now: {now['temperature_2m']}°C, humidity {now['relative_humidity_2m']}%, "
        f"wind {now['wind_speed_10m']} km/h",
        f"Today: {day['temperature_2m_min'][0]}°C to {day['temperature_2m_max'][0]}°C, "
        f"rain chance {day['precipitation_probability_max'][0]}%",
    ]


def news(url, limit=2):
    items = ET.fromstring(fetch(url)).findall("./channel/item")[:limit]
    if not items:
        raise ValueError("no news items in feed")
    return [
        f"[{item.findtext('title', '').strip()}]({item.findtext('link', '').strip()})"
        for item in items
    ]


def send_email(report):
    sender = os.getenv("GMAIL_SENDER") or input("Gmail address: ").strip()
    receiver = os.getenv("GMAIL_RECEIVER") or input("Email recipient: ").strip()
    password = os.getenv("GMAIL_APP_PASSWORD")
    if not password:
        if os.getenv("GITHUB_ACTIONS"):
            raise RuntimeError(
                "Set GMAIL_SENDER, GMAIL_RECEIVER, and GMAIL_APP_PASSWORD "
                "in GitHub Actions secrets."
            )
        password = getpass.getpass("Gmail App Password (hidden): ")

    message = EmailMessage()
    message["Subject"] = f"Daily Brief - {datetime.now(IST):%d %b %Y} - {CITY}"
    message["From"] = sender
    message["To"] = receiver
    message.set_content(report)

    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, timeout=30, context=ssl.create_default_context()
    ) as server:
        server.login(sender, password.replace(" ", ""))
        server.send_message(message)
    print(f"Email sent to {receiver}")


def main():
    sections = [(f"Weather - {CITY}", weather)]
    sections += [(title, lambda u=url: news(u)) for title, url in FEEDS.items()]

    report = [f"# Daily Brief - {datetime.now(IST):%d %b %Y, %I:%M %p} IST"]
    failed = 0
    for title, build in sections:
        report.append(f"\n## {title}")
        try:
            report += [f"- {line}" for line in build()]
        except Exception as error:
            failed += 1
            report.append(f"- Unavailable: {error}")

    text = "\n".join(report)
    print(text)

    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as file:
            file.write(text + "\n")

    send_email(text)

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
