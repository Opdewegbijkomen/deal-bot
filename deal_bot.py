"""
Deal-bot: leest de nieuwste deals van Pepper.com (NL) en stuurt
prijsfouten en deals op jouw producten naar Telegram (of Discord).

Instellen: zet je zoekwoorden in config.json en je Telegram-gegevens
in de GitHub-secrets TELEGRAM_TOKEN en TELEGRAM_CHAT_ID (zie LEESMIJ.md).
"""

import html
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

FEED_URL = "https://nl.pepper.com/rss/nieuw"
SEEN_FILE = "seen.json"
CONFIG_FILE = "config.json"
MAX_SEEN = 1000
USER_AGENT = "Mozilla/5.0 (compatible; deal-meldbot/1.0)"

NS = {
    "pepper": "http://www.pepper.com/rss",
    "media": "http://search.yahoo.com/mrss/",
}


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fetch_feed(url=FEED_URL):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def parse_feed(xml_bytes):
    root = ET.fromstring(xml_bytes)
    deals = []
    for item in root.iter("item"):
        merchant = item.find("pepper:merchant", NS)
        thumb = item.find("media:thumbnail", NS)
        deals.append({
            "id": (item.findtext("guid") or item.findtext("link") or "").strip(),
            "title": (item.findtext("title") or "").strip(),
            "link": (item.findtext("guid") or item.findtext("link") or "").strip(),
            "category": (item.findtext("category") or "").strip(),
            "shop": merchant.get("name", "") if merchant is not None else "",
            "price": merchant.get("price", "") if merchant is not None else "",
            "image": thumb.get("url", "") if thumb is not None else "",
            "shop_link": shop_link(item.findtext("description") or "",
                                   item.findtext("guid") or item.findtext("link") or ""),
        })
    return deals


def shop_link(description, pepper_url):
    """Link naar de winkel: een directe Amazon-link uit de tekst als die er is,
    anders Pepper's eigen doorstuurlink naar de winkel."""
    for href in re.findall(r'href="([^"]+)"', description):
        href = html.unescape(href)
        if re.search(r"https?://(www\.)?(amazon\.[a-z.]+|amzn\.(to|eu))/", href):
            return href
    m = re.search(r"-(\d+)/?$", pepper_url.split("?")[0])
    return f"https://nl.pepper.com/visit/threadmain/{m.group(1)}" if m else ""


def find_match(text, words):
    """Geeft het eerste zoekwoord terug dat als los woord in de tekst staat."""
    for word in words:
        word = word.strip().lower()
        if word and re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text):
            return word
    return None


def why_interesting(deal, config):
    text = f"{deal['title']} {deal['category']}".lower()
    hit = find_match(text, config.get("prijsfout_woorden", []))
    if hit:
        return f"🚨 Mogelijke prijsfout ({hit})"
    hit = find_match(text, config.get("producten", []))
    if hit:
        return f"🔎 Product op je lijst: {hit}"
    shop = deal["shop"].lower()
    for wanted in config.get("winkels", []):
        if wanted.strip() and wanted.strip().lower() in shop:
            return f"🛒 Deal bij {deal['shop']}"
    categories = [c.strip().lower() for c in config.get("categorieen", [])]
    if deal["category"].strip().lower() in categories:
        return f"🏷️ Categorie: {deal['category']}"
    return None


def send_discord(webhook, payload):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        webhook,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    urllib.request.urlopen(req, timeout=30)
    time.sleep(1)  # Discord niet te snel achter elkaar berichten sturen


def send_telegram(token, chat_id, text, api_base="https://api.telegram.org", buttons=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": [buttons]}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{api_base}/bot{token}/sendMessage",
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    urllib.request.urlopen(req, timeout=30)
    time.sleep(1)


def telegram_text(deal, reason):
    details = " · ".join(x for x in [deal["price"], deal["shop"]] if x)
    lines = [f"<b>{html.escape(reason)}</b>",
             f'<a href="{html.escape(deal["link"], quote=True)}">{html.escape(deal["title"])}</a>']
    if details:
        lines.append(html.escape(details))
    return "\n".join(lines)


def deal_buttons(deal):
    buttons = []
    if deal.get("shop_link"):
        label = "🛒 Naar Amazon" if "amazon" in deal["shop"].lower() else "🛒 Naar de winkel"
        buttons.append({"text": label, "url": deal["shop_link"]})
    if deal["link"]:
        buttons.append({"text": "Bekijk op Pepper", "url": deal["link"]})
    return buttons


class Notifier:
    """Stuurt berichten naar Telegram en/of Discord, afhankelijk van wat is ingesteld."""

    def __init__(self):
        self.webhook = os.environ.get("DISCORD_WEBHOOK", "").strip()
        self.tg_token = os.environ.get("TELEGRAM_TOKEN", "").strip()
        self.tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        self.tg_api = os.environ.get("TELEGRAM_API", "https://api.telegram.org")
        if not self.webhook and not (self.tg_token and self.tg_chat):
            sys.exit("Geen meldingskanaal ingesteld. Zet TELEGRAM_TOKEN en "
                     "TELEGRAM_CHAT_ID (of DISCORD_WEBHOOK) als secret in GitHub.")

    def text(self, message):
        if self.tg_token and self.tg_chat:
            send_telegram(self.tg_token, self.tg_chat, html.escape(message), self.tg_api)
        if self.webhook:
            send_discord(self.webhook, {"username": "Deal-bot", "content": message})

    def deal(self, deal, reason):
        if self.tg_token and self.tg_chat:
            send_telegram(self.tg_token, self.tg_chat, telegram_text(deal, reason),
                          self.tg_api, deal_buttons(deal))
        if self.webhook:
            send_discord(self.webhook, deal_message(deal, reason))


def deal_message(deal, reason):
    details = " · ".join(x for x in [deal["price"], deal["shop"]] if x)
    embed = {
        "title": deal["title"][:250],
        "url": deal["link"],
        "description": (f"**{reason}**\n{details}"
                        + (f"\n[🛒 Naar de winkel]({deal['shop_link']})" if deal.get("shop_link") else "")).strip(),
        "color": 0xE53935 if reason.startswith("🚨") else 0x1E88E5,
    }
    if deal["image"]:
        embed["thumbnail"] = {"url": deal["image"]}
    return {"username": "Deal-bot", "embeds": [embed]}


def main():
    notify = Notifier()

    config = load_json(CONFIG_FILE, {})
    seen = load_json(SEEN_FILE, None)
    first_run = seen is None
    seen = seen or []

    try:
        deals = parse_feed(fetch_feed())
    except Exception as e:  # Pepper even onbereikbaar: volgende run gewoon opnieuw
        print(f"::warning::Pepper-feed niet bereikbaar ({e}), volgende run probeert opnieuw")
        return

    if os.environ.get("VOORBEELD", "").lower() == "true":
        # Stuurt voorbeeldmeldingen met een echte deal, zonder iets op te slaan.
        amazon = [d for d in deals if "amazon" in d["shop"].lower()]
        if amazon:
            notify.text("👀 Voorbeeld met een echte Amazon-deal van nu:")
            notify.deal(amazon[0], f"🛒 Deal bij {amazon[0]['shop']}")
            print("Amazon-voorbeeld verstuurd:", amazon[0]["title"])
            return
        notify.text("👀 Er staat nu geen Amazon-deal tussen de nieuwste deals, "
                    "dus hier een voorbeeld met een andere echte deal:")
        sample = deals[0]
        for reason in ["🚨 Mogelijke prijsfout (prijsfout)",
                       "🔎 Product op je lijst: parfum",
                       f"🏷️ Categorie: {sample['category'] or 'Elektronica'}"]:
            notify.deal(sample, reason)
        print("Voorbeeldmeldingen verstuurd.")
        return

    new_deals = [d for d in deals if d["id"] and d["id"] not in seen]

    if first_run:
        # Eerste keer: niet alle oude deals spammen, alleen laten weten dat het werkt.
        notify.text("✅ Deal-bot is actief! Vanaf nu krijg je hier prijsfouten "
                    "en deals op je producten.")
        sent = 0
    else:
        sent = 0
        for deal in reversed(new_deals):  # oudste eerst
            reason = why_interesting(deal, config)
            if reason:
                notify.deal(deal, reason)
                sent += 1

    seen = ([d["id"] for d in new_deals] + seen)[:MAX_SEEN]
    save_json(SEEN_FILE, seen)
    print(f"{len(deals)} deals gelezen, {len(new_deals)} nieuw, {sent} gemeld.")


if __name__ == "__main__":
    main()
