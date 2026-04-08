import json
import os
import urllib.request

# ── INIT ENVIRONMENT VARIABLES ────────────────────────────────────────────────
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')


# ═════════════════════════════════════════════════════════════════════════════
#  TELEGRAM API HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def send_telegram_notification(chat_id: str, text: str) -> None:
    """Pusht eine Benachrichtigung an den Endnutzer in Telegram."""
    if not BOT_TOKEN or BOT_TOKEN == "dummy":
        print("[NOTIFICATION] Dummy token – skipping Telegram send.")
        return
        
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id, 
        "text": text, 
        "parse_mode": "Markdown"
    }).encode("utf-8")
    
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req)
        print("[NOTIFICATION] Telegram message sent successfully.")
    except Exception as e:
        print(f"[NOTIFICATION] Error sending Telegram message: {e}")


# ═════════════════════════════════════════════════════════════════════════════
#  LAMBDA HANDLER
# ═════════════════════════════════════════════════════════════════════════════

def lambda_handler(event, context):
    detail = event['detail']
    order_id = detail['orderId']
    item = detail.get('item', 'dein Essen')
    chat_id = detail.get('chatId')
    message = detail.get('message', f'Deine Bestellung ({item}) ist abholbereit!')

    print(f"[NOTIFICATION] Evaluating notification for {order_id}")

    if not chat_id:
        print("[NOTIFICATION] No chatId in event – skipping.")
        return True

    text = (
        f"🎉 *Bestellung fertig!*\n\n"
        f"🍽️ {item}\n"
        f"✅ {message}\n\n"
        f"Bitte komm zur Abholung! 🏃"
    )
    
    send_telegram_notification(chat_id, text)
    return True
