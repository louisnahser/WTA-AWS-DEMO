import json
import os
import urllib.request
import urllib.parse

bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')


def send_telegram_message(chat_id, text):
    if not bot_token or bot_token == "dummy":
        print("[NOTIFICATION] Dummy token – skipping Telegram send.")
        return
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req)
        print("[NOTIFICATION] Telegram message sent successfully.")
    except Exception as e:
        print(f"[NOTIFICATION] Error sending Telegram message: {e}")


def lambda_handler(event, context):
    detail = event['detail']
    order_id = detail['orderId']
    item = detail.get('item', 'dein Essen')
    chat_id = detail.get('chatId')
    message = detail.get('message', f'Deine Bestellung ({item}) ist abholbereit!')

    print(f"[NOTIFICATION] Sending pickup notification for order {order_id} to chat {chat_id}")

    if not chat_id:
        print("[NOTIFICATION] No chatId in event – cannot send notification.")
        return True

    text = (
        f"🎉 *Bestellung fertig!*\n\n"
        f"🍽️ {item}\n"
        f"✅ {message}\n\n"
        f"Bitte komm zur Abholung! 🏃"
    )
    send_telegram_message(chat_id, text)
    return True
