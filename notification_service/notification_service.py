import json
import os
import urllib.request

# ── INITIALISIERUNG ───────────────────────────────────────────────────────────

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")


# ── HELPER ────────────────────────────────────────────────────────────────────

def telegram_nachricht_senden(chat_id, text):
    """Sendet eine Textnachricht an einen Telegram-User via Bot API."""
    if not BOT_TOKEN or BOT_TOKEN == "dummy":
        print(f"[SKIP] Kein Bot-Token. Nachricht wäre: {text}")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown",
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req)
    except Exception as e:
        print(f"[FEHLER] Telegram API: {e}")


# ── HANDLER ───────────────────────────────────────────────────────────────────

def lambda_handler(event, context):
    """Wird von EventBridge ausgelöst wenn eine Bestellung fertig ist.
    Sendet eine Push-Nachricht an den Kunden via Telegram."""

    bestellung = event["detail"]
    chat_id = bestellung.get("chatId")
    item = bestellung.get("item", "dein Essen")
    nachricht = bestellung.get("message", f"Deine Bestellung ({item}) ist abholbereit!")

    # Nur senden wenn der Kunde eine Chat-ID angegeben hat
    if not chat_id:
        print("[SKIP] Keine Chat-ID — keine Benachrichtigung.")
        return

    telegram_nachricht_senden(chat_id,
        f"🎉 *Bestellung fertig!*\n\n"
        f"🍽️ {item}\n"
        f"✅ {nachricht}\n\n"
        f"Bitte komm zur Abholung! 🏃"
    )
