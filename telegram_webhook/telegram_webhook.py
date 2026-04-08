import json
import os
import uuid
import boto3
import urllib.request
from datetime import datetime, timezone

# ── INIT AWS CLIENTS ──────────────────────────────────────────────────────────
dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

TABLE_NAME = os.environ.get('TABLE_NAME')
BUS_NAME = os.environ.get('BUS_NAME')
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')

db_table = dynamodb.Table(TABLE_NAME)

# ── CONSTANTS ────────────────────────────────────────────────────────────────
RICK_ROLL_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
MENU_TEXT = (
    "🍕 *Speisekarte:*\n"
    "1. Pizza Margherita\n"
    "2. Pizza Salami\n"
    "3. Pad Thai\n"
    "4. Green Curry\n"
    "5. Burger Classic\n\n"
    "Tippe einfach den Namen oder eine Nummer ein 👇"
)


# ═════════════════════════════════════════════════════════════════════════════
#  DATABASE HELPERS (Single Table Design)
# ═════════════════════════════════════════════════════════════════════════════

def fetch_user_session(chat_id: int) -> dict:
    """Lädt den gespeicherten Wizard-Status eines Nutzers aus der DB."""
    pk = f"CHAT#{chat_id}"
    res = db_table.get_item(Key={"PK": pk})
    return res.get("Item", {})

def save_user_session(chat_id: int, current_state: str, extra_data: dict = None) -> None:
    """Speichert den aktuellen Wizard-Status (z. B. welchen Schritt er als nächstes tun soll)."""
    item = {"PK": f"CHAT#{chat_id}", "state": current_state}
    if extra_data:
        item.update(extra_data)
    db_table.put_item(Item=item)

def clear_user_session(chat_id: int) -> None:
    """Löscht den Workflow-Status, wenn die Bestellung fertig oder abgebrochen ist."""
    db_table.delete_item(Key={"PK": f"CHAT#{chat_id}"})

def save_new_order(chat_id: int, customer: str, item: str) -> str:
    """Legt eine fertige Bestellung in der Datenbank (sicher & auditierbar) ab."""
    order_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    
    db_table.put_item(
        Item={
            "PK": f"ORDER#{order_id}",
            "orderId": order_id,
            "customer": customer,
            "item": item,
            "chatId": str(chat_id),
            "status": "PREPARING",
            "progress": "0%",
            "timestamp": timestamp,
        }
    )
    return order_id


# ═════════════════════════════════════════════════════════════════════════════
#  EVENT & NOTIFICATION HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def publish_order_placed_event(order_id: str, chat_id: int, customer: str, item: str) -> None:
    """Teilt der Küche asynchron mit EventBridge mit, dass es Arbiet gibt."""
    eventbridge.put_events(
        Entries=[
            {
                "Source": "restaurant.orders",
                "DetailType": "NewOrderPlaced",
                "Detail": json.dumps({
                    "orderId": order_id,
                    "customer": customer,
                    "item": item,
                    "chatId": str(chat_id),
                }),
                "EventBusName": BUS_NAME,
            }
        ]
    )

def _send_telegram_api_request(method: str, payload: dict) -> None:
    """Interne Hilfsfunktion um beliebige Telegram API Endpunkte aufzurufen."""
    if not BOT_TOKEN or BOT_TOKEN == "dummy":
        print(f"[API_SKIP] Dummy token. Would call {method} with {payload}")
        return
        
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    
    try:
        urllib.request.urlopen(req)
    except Exception as e:
        print(f"[ERROR] Failed to call Telegram {method}: {e}")

def reply_with_text(chat_id: int, text: str, parse_mode: str = "Markdown") -> None:
    """Sendet eine einfache Textnachricht zurück."""
    _send_telegram_api_request("sendMessage", {
        "chat_id": chat_id, 
        "text": text, 
        "parse_mode": parse_mode
    })

def reply_with_checkout_offer(chat_id: int, customer: str, item: str) -> None:
    """Sendet die Zusammenfassung inklusive Inline-Buttons für Checkout."""
    inline_keyboard = {
        "inline_keyboard": [
            [
                {"text": "💳 Jetzt bezahlen", "callback_data": "confirm_order"},
                {"text": "❌ Abbrechen", "callback_data": "cancel_order"},
            ]
        ]
    }
    msg_text = (
        f"📋 *Bestellübersicht*\n\n"
        f"👤 Kunde: {customer}\n"
        f"🍽️ Gericht: {item}\n\n"
        f"Stimmt das so?"
    )
    _send_telegram_api_request("sendMessage", {
        "chat_id": chat_id,
        "text": msg_text,
        "parse_mode": "Markdown",
        "reply_markup": inline_keyboard,
    })

def acknowledge_button_click(callback_query_id: str, popup_text: str = "") -> None:
    """Beendet die endlos ladende "Uhr" auf gedrückten Telegram-Buttons."""
    _send_telegram_api_request("answerCallbackQuery", {
        "callback_query_id": callback_query_id, 
        "text": popup_text
    })


# ═════════════════════════════════════════════════════════════════════════════
#  BUSINESS LOGIC & WORKFLOW ROUTING (lambda handler)
# ═════════════════════════════════════════════════════════════════════════════

def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body", "{}"))
    except Exception:
        return {"statusCode": 200, "body": "ok"}

    # 1. Behandle Button-Klicks (Zahlung / Abbrechen)
    if "callback_query" in body:
        return handle_inline_button(body["callback_query"])

    # 2. Behandle normale Text-Nachrichten
    if "message" in body:
        return handle_text_message(body["message"])

    return {"statusCode": 200, "body": "ok"}


def handle_inline_button(cq: dict) -> dict:
    """Wird getriggert, wenn der User 'Bezahlen' oder 'Abbrechen' klickt."""
    cq_id = cq["id"]
    chat_id = cq["message"]["chat"]["id"]
    action = cq.get("data", "")
    
    if action == "confirm_order":
        session = fetch_user_session(chat_id)
        if session.get("state") == "CONFIRM":
            # State auslesen -> DB aufräumen -> Bestellung final aufgeben
            customer = session.get("customer", "Gast")
            item = session.get("item", "Unbekannt")
            clear_user_session(chat_id)
            
            order_id = save_new_order(chat_id, customer, item)
            publish_order_placed_event(order_id, chat_id, customer, item)
            
            acknowledge_button_click(cq_id, "Zahlung wird vorbereitet... 💳")
            reply_with_text(
                chat_id,
                f"💳 *Sicheres Bezahlportal*\n\nBitte hier abschließen:\n{RICK_ROLL_URL}\n\n"
                f"✅ Deine Order-ID lautetet: `{order_id}`\n\n"
                f"Nutze `/status {order_id}` zum Prüfen."
            )
        else:
            acknowledge_button_click(cq_id, "Ups, keine aktive Bestellung gefunden.")
            
    elif action == "cancel_order":
        clear_user_session(chat_id)
        acknowledge_button_click(cq_id, "Wurde storniert.")
        reply_with_text(chat_id, "❌ Bestellung abgebrochen. Schreibe /bestellen für einen Neustart.")

    return {"statusCode": 200, "body": "ok"}


def handle_text_message(msg: dict) -> dict:
    """Wird getriggert bei Bot-Kommandos oder normalen Chat-Antworten im Workflow."""
    chat_id = msg["chat"]["id"]
    text = msg.get("text", "").strip()
    username = msg["from"].get("first_name", "Gast")

    session = fetch_user_session(chat_id)
    current_state = session.get("state", "IDLE")

    # Standard-Kommando überschreibt lokalen Workflow-Status
    if text.startswith("/bestellen") or text.startswith("/start"):
        save_user_session(chat_id, "ASK_NAME")
        reply_with_text(chat_id, "🍽️ Willkommen im Restaurant!\n\nAuf welchen Namen darsi ch die Bestellung schreiben?")
        return {"statusCode": 200, "body": "ok"}
        
    if text.startswith("/status"):
        check_order_status(chat_id, text)
        return {"statusCode": 200, "body": "ok"}

    # Wizard-Step-Logik
    if current_state == "ASK_NAME":
        name = text if text else username
        save_user_session(chat_id, "ASK_ITEM", {"customer": name})
        reply_with_text(chat_id, f"Hallo {name}! 👋\n\n{MENU_TEXT}")
        
    elif current_state == "ASK_ITEM":
        if not text:
            reply_with_text(chat_id, "Bitte wähle ein Gericht aus der Liste.")
        else:
            customer = session.get("customer", username)
            save_user_session(chat_id, "CONFIRM", {"customer": customer, "item": text})
            reply_with_checkout_offer(chat_id, customer, text)
            
    else:
        # IDLE oder Fallback
        reply_with_text(
            chat_id,
            "🤖 Ich verstehe das nicht ganz.\n\n"
            "/bestellen – Neue Bestellung aufgeben\n"
            "/status <ID> – Status pürfen\n"
        )

    return {"statusCode": 200, "body": "ok"}


def check_order_status(chat_id: int, message_text: str):
    """Zieht den aktuellen Status aus der DB basierend auf dem Command."""
    parts = message_text.split()
    if len(parts) < 2:
        return reply_with_text(chat_id, "Bitte gib deine Order-ID an: `/status <ID>`")
        
    order_id = parts[1].strip()
    res = db_table.get_item(Key={"PK": f"ORDER#{order_id}"})
    order = res.get("Item")
    
    if not order:
        reply_with_text(chat_id, f"❓ Die Bestellung `{order_id}` haben wir nicht auf dem Radar.")
    else:
        status_code = order.get("status", "?")
        progress = order.get("progress", "0%")
        emoji = "✅" if status_code == "READY" else "👨‍🍳"
        desc = "Liegt abholbereit vorn!" if status_code == "READY" else "Bruzzelt noch in der Küche..."
        
        reply_with_text(
            chat_id,
            f"{emoji} *Status-Update*\n"
            f"Gericht: {order['item']}\n"
            f"Kunde: {order.get('customer', '?')}\n"
            f"Fortschritt: {progress}\n\n_{desc}_"
        )
