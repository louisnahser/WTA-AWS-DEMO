import json
import os
import uuid
import boto3
import urllib.request
import urllib.parse
from datetime import datetime, timezone

dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

table_name = os.environ.get('TABLE_NAME')
conv_table_name = os.environ.get('CONV_TABLE_NAME')
bus_name = os.environ.get('BUS_NAME')
bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')

orders_table = dynamodb.Table(table_name)
conv_table = dynamodb.Table(conv_table_name)

RICK_ROLL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

MENU = (
    "🍕 *Speisekarte:*\n"
    "1. Pizza Margherita\n"
    "2. Pizza Salami\n"
    "3. Pad Thai\n"
    "4. Green Curry\n"
    "5. Burger Classic\n\n"
    "Einfach den Namen eingeben 👇"
)

# ── TELEGRAM API HELPERS ──────────────────────────────────────────────────────

def _call_api(method, payload):
    if not bot_token or bot_token == "dummy":
        print(f"[WEBHOOK] Dummy token – skipping {method}")
        return
    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req)
    except Exception as e:
        print(f"[WEBHOOK] API error ({method}): {e}")


def send_message(chat_id, text, reply_markup=None, parse_mode="Markdown"):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    _call_api("sendMessage", payload)


def answer_callback(callback_query_id, text=""):
    _call_api("answerCallbackQuery", {"callback_query_id": callback_query_id, "text": text})


# ── CONVERSATION STATE (DynamoDB) ─────────────────────────────────────────────

def get_state(chat_id):
    res = conv_table.get_item(Key={"chatId": str(chat_id)})
    return res.get("Item", {})


def set_state(chat_id, state, data=None):
    item = {"chatId": str(chat_id), "state": state}
    if data:
        item.update(data)
    conv_table.put_item(Item=item)


def clear_state(chat_id):
    conv_table.delete_item(Key={"chatId": str(chat_id)})


# ── ORDER PLACEMENT ───────────────────────────────────────────────────────────

def place_order(chat_id, customer, item):
    order_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    orders_table.put_item(
        Item={
            "orderId": order_id,
            "customer": customer,
            "item": item,
            "chatId": str(chat_id),
            "status": "PREPARING",
            "progress": "0%",
            "timestamp": timestamp,
        }
    )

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
                "EventBusName": bus_name,
            }
        ]
    )
    return order_id


# ── MAIN HANDLER ─────────────────────────────────────────────────────────────

def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body", "{}"))
    except Exception:
        return {"statusCode": 200, "body": "ok"}

    # ── CALLBACK QUERY (inline keyboard button press) ─────────────────────────
    if "callback_query" in body:
        cq = body["callback_query"]
        cq_id = cq["id"]
        chat_id = cq["message"]["chat"]["id"]
        data = cq.get("data", "")

        if data == "confirm_order":
            st = get_state(chat_id)
            if st.get("state") == "CONFIRM":
                customer = st.get("customer", "Gast")
                item = st.get("item", "Unbekannt")
                order_id = place_order(chat_id, customer, item)
                clear_state(chat_id)
                answer_callback(cq_id, "Zahlung wird verarbeitet... 💳")
                send_message(
                    chat_id,
                    f"💳 *Sicheres Bezahlportal*\n\nBitte vervollständige deine Zahlung:\n{RICK_ROLL}\n\n"
                    f"✅ Bestellung aufgegeben!\nDeine Order-ID: `{order_id}`\n\n"
                    f"Nutze `/status {order_id}` um den Status zu prüfen."
                )
            else:
                answer_callback(cq_id, "Keine aktive Bestellung gefunden.")
        elif data == "cancel_order":
            clear_state(chat_id)
            answer_callback(cq_id, "Bestellung storniert.")
            send_message(chat_id, "❌ Bestellung abgebrochen. Schreibe /bestellen um neu zu starten.")

        return {"statusCode": 200, "body": "ok"}

    # ── NORMAL MESSAGE ────────────────────────────────────────────────────────
    if "message" not in body:
        return {"statusCode": 200, "body": "ok"}

    msg = body["message"]
    chat_id = msg["chat"]["id"]
    text = msg.get("text", "").strip()
    username = msg["from"].get("first_name", "Gast")

    st = get_state(chat_id)
    current_state = st.get("state", "IDLE")

    # ── Command: /bestellen ──────────────────────────────────────────────────
    if text.startswith("/bestellen") or text.startswith("/start"):
        set_state(chat_id, "ASK_NAME")
        send_message(
            chat_id,
            f"🍽️ Willkommen beim Restaurant-Bot!\n\nWie ist dein Name? _(Für die Bestellung)_"
        )

    # ── Command: /status ─────────────────────────────────────────────────────
    elif text.startswith("/status"):
        parts = text.split()
        if len(parts) < 2:
            send_message(chat_id, "Bitte gib deine Order-ID an: `/status <ID>`")
        else:
            order_id = parts[1].strip()
            res = orders_table.get_item(Key={"orderId": order_id})
            order = res.get("Item")
            if not order:
                send_message(chat_id, f"❓ Bestellung `{order_id}` nicht gefunden.")
            else:
                status = order.get("status", "?")
                progress = order.get("progress", "0%")
                emoji = "✅" if status == "READY" else "👨‍🍳"
                desc = "Abholbereit!" if status == "READY" else "Wird zubereitet..."
                send_message(
                    chat_id,
                    f"{emoji} *Bestellstatus*\n"
                    f"Gericht: {order['item']}\n"
                    f"Kunde: {order.get('customer', '?')}\n"
                    f"Fortschritt: {progress}\n"
                    f"Status: {desc}"
                )

    # ── Command: /hilfe ──────────────────────────────────────────────────────
    elif text.startswith("/hilfe") or text.startswith("/help"):
        send_message(
            chat_id,
            "🤖 *Restaurant-Bot Hilfe*\n\n"
            "/bestellen – Neue Bestellung aufgeben\n"
            "/status <ID> – Bestellstatus abfragen\n"
            "/hilfe – Diese Hilfe anzeigen"
        )

    # ── State: ASK_NAME ──────────────────────────────────────────────────────
    elif current_state == "ASK_NAME":
        name = text if text else username
        set_state(chat_id, "ASK_ITEM", {"customer": name})
        send_message(chat_id, f"Hallo, {name}! 👋\n\n{MENU}")

    # ── State: ASK_ITEM ──────────────────────────────────────────────────────
    elif current_state == "ASK_ITEM":
        if not text:
            send_message(chat_id, "Bitte wähle ein Gericht aus der Speisekarte 👆")
            return {"statusCode": 200, "body": "ok"}
        customer = st.get("customer", username)
        set_state(chat_id, "CONFIRM", {"customer": customer, "item": text})
        inline_keyboard = {
            "inline_keyboard": [
                [
                    {"text": "💳 Jetzt bezahlen", "callback_data": "confirm_order"},
                    {"text": "❌ Abbrechen", "callback_data": "cancel_order"},
                ]
            ]
        }
        send_message(
            chat_id,
            f"📋 *Bestellübersicht*\n\n"
            f"👤 Name: {customer}\n"
            f"🍽️ Gericht: {text}\n\n"
            f"Alles korrekt?",
            reply_markup=inline_keyboard,
        )

    # ── Fallback ──────────────────────────────────────────────────────────────
    else:
        send_message(
            chat_id,
            "🤖 Ich verstehe das nicht ganz.\n\n"
            "/bestellen – Neue Bestellung starten\n"
            "/status <ID> – Bestellstatus\n"
            "/hilfe – Alle Befehle"
        )

    return {"statusCode": 200, "body": json.dumps("OK")}
