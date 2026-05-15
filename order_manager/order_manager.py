import json
import os
import uuid
from datetime import datetime, timezone

import boto3

# ── INITIALISIERUNG ───────────────────────────────────────────────────────────

dynamodb = boto3.resource("dynamodb")
eventbridge = boto3.client("events")

TABLE_NAME = os.environ["TABLE_NAME"]
BUS_NAME = os.environ["BUS_NAME"]

db_table = dynamodb.Table(TABLE_NAME)


# ── HELPER [inkl. HTML TEMPLATES] ────────────────────────────────────────────────────────────

ORDER_FORM_HTML = """<!DOCTYPE html>
    <html lang="de">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Restaurant Bestellung</title>
        <style>
            * { box-sizing: border-box; margin: 0; padding: 0; }
            body { font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #1a1a2e; color: #eee; min-height: 100vh; display: flex; align-items: center; justify-content: center; }
            .container { background: #16213e; padding: 2rem; border-radius: 16px; width: 90%; max-width: 400px; box-shadow: 0 8px 32px rgba(0,0,0,0.3); }
            h1 { text-align: center; margin-bottom: 1.5rem; font-size: 1.5rem; }
            label { display: block; margin-bottom: 0.3rem; font-size: 0.9rem; color: #aaa; }
            input, select { width: 100%; padding: 0.8rem; margin-bottom: 1rem; border: 1px solid #333; border-radius: 8px; background: #0f3460; color: #eee; font-size: 1rem; }
            button { width: 100%; padding: 1rem; background: #e94560; color: white; border: none; border-radius: 8px; font-size: 1.1rem; font-weight: bold; cursor: pointer; }
            button:disabled { background: #555; }
            .success { text-align: center; padding: 2rem 0; }
            .success h2 { color: #4ecca3; margin-bottom: 0.5rem; }
            .hint { font-size: 0.75rem; color: #666; margin-top: -0.7rem; margin-bottom: 1rem; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Bestellen</h1>
            <form id="orderForm">
                <label for="customer">Dein Name</label>
                <input type="text" id="customer" required placeholder="z.B. Max">

                <label for="item">Gericht</label>
                <select id="item" required>
                    <option value="">Bitte waehlen...</option>
                    <option value="Pizza Margherita">Pizza Margherita</option>
                    <option value="Pizza Salami">Pizza Salami</option>
                    <option value="Pad Thai">Pad Thai</option>
                    <option value="Green Curry">Green Curry</option>
                    <option value="Burger Classic">Burger Classic</option>
                </select>

                <label for="chatId">Telegram Chat-ID (optional)</label>
                <input type="text" id="chatId" placeholder="Fuer Push-Benachrichtigung">
                <p class="hint">Schreib @userinfobot auf Telegram fuer deine ID</p>

                <button type="submit">Jetzt bestellen!</button>
            </form>
            <div id="result" class="success" style="display:none">
                <h2>Bestellt!</h2>
                <p id="resultMsg"></p>
            </div>
        </div>
        <script>
            document.getElementById('orderForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const btn = e.target.querySelector('button');
                btn.disabled = true;
                btn.textContent = 'Wird gesendet...';
                const body = {
                    customer: document.getElementById('customer').value,
                    item: document.getElementById('item').value,
                    chatId: document.getElementById('chatId').value || undefined
                };
                try {
                    const base = window.location.pathname.replace(/\\/$/, '');
                    const res = await fetch(base + '/orders', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify(body)
                    });
                    const data = await res.json();
                    document.getElementById('orderForm').style.display = 'none';
                    document.getElementById('result').style.display = 'block';
                    document.getElementById('resultMsg').textContent = data.item + ' ist unterwegs!';
                } catch (err) {
                    btn.disabled = false;
                    btn.textContent = 'Jetzt bestellen!';
                    alert('Fehler: ' + err.message);
                }
            });
        </script>
    </body>
    </html>"""
    
DASHBOARD_HTML = """<!DOCTYPE html>
    <html lang="de">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Restaurant Dashboard</title>
        <style>
            * { box-sizing: border-box; margin: 0; padding: 0; }
            body { font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #0a0a1a; color: #eee; padding: 2rem; }
            h1 { text-align: center; margin-bottom: 0.5rem; font-size: 2rem; }
            .subtitle { text-align: center; color: #666; margin-bottom: 2rem; }
            .stats { display: flex; gap: 1rem; justify-content: center; margin-bottom: 2rem; }
            .stat { background: #16213e; padding: 1rem 2rem; border-radius: 12px; text-align: center; }
            .stat .number { font-size: 2rem; font-weight: bold; }
            .stat .label { font-size: 0.8rem; color: #aaa; }
            table { width: 100%; border-collapse: collapse; }
            th { background: #16213e; padding: 0.8rem; text-align: left; font-size: 0.85rem; color: #aaa; text-transform: uppercase; }
            td { padding: 0.8rem; border-bottom: 1px solid #1a1a3e; font-size: 1rem; }
            tr.new { animation: flash 1s ease; }
            @keyframes flash { 0% { background: rgba(233,69,96,0.3); } 100% { background: transparent; } }
            .status { padding: 0.3rem 0.8rem; border-radius: 20px; font-size: 0.85rem; font-weight: bold; }
            .status-ORDERED { background: #f0c040; color: #000; }
            .status-PREPARING { background: #e07020; color: #fff; }
            .status-READY { background: #4ecca3; color: #000; }
            .empty { text-align: center; padding: 4rem; color: #444; font-size: 1.2rem; }
        </style>
    </head>
    <body>
        <h1>Restaurant Live</h1>
        <p class="subtitle">Bestellungen in Echtzeit</p>
        <div class="stats">
            <div class="stat"><div class="number" id="totalCount">0</div><div class="label">Bestellungen</div></div>
            <div class="stat"><div class="number" id="preparingCount">0</div><div class="label">In Zubereitung</div></div>
            <div class="stat"><div class="number" id="readyCount">0</div><div class="label">Fertig</div></div>
        </div>
        <table>
            <thead><tr><th>#</th><th>Name</th><th>Gericht</th><th>Status</th><th>Zeit</th></tr></thead>
            <tbody id="orderBody"></tbody>
        </table>
        <div id="empty" class="empty">Warte auf Bestellungen...</div>
        <script>
            let knownIds = new Set();
            async function poll() {
                try {
                    const base = window.location.pathname.replace(/\\/dashboard$/, '');
                    const res = await fetch(base + '/orders');
                    const orders = await res.json();

                    document.getElementById('totalCount').textContent = orders.length;
                    document.getElementById('preparingCount').textContent = orders.filter(o => o.status === 'PREPARING' || o.status === 'ORDERED').length;
                    document.getElementById('readyCount').textContent = orders.filter(o => o.status === 'READY').length;

                    const tbody = document.getElementById('orderBody');
                    const empty = document.getElementById('empty');
                    if (orders.length === 0) { empty.style.display = 'block'; tbody.innerHTML = ''; return; }
                    empty.style.display = 'none';

                    orders.sort((a, b) => (b.timestamp || '').localeCompare(a.timestamp || ''));

                    tbody.innerHTML = orders.map((o, i) => {
                        const isNew = !knownIds.has(o.orderId);
                        if (isNew) knownIds.add(o.orderId);
                        const time = o.timestamp ? new Date(o.timestamp).toLocaleTimeString('de-DE') : '-';
                        return '<tr class="' + (isNew ? 'new' : '') + '">' +
                            '<td>' + (orders.length - i) + '</td>' +
                            '<td>' + (o.customer || '?') + '</td>' +
                            '<td>' + (o.item || '?') + '</td>' +
                            '<td><span class="status status-' + o.status + '">' + o.status + '</span></td>' +
                            '<td>' + time + '</td></tr>';
                    }).join('');
                } catch (e) { console.error('Poll error:', e); }
            }
            setInterval(poll, 2000);
            poll();
        </script>
    </body>
    </html>"""

def bestellung_speichern(customer, item, chat_id=None):
    """Legt eine neue Bestellung in DynamoDB an und gibt die Order-ID zurück."""
    order_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    db_table.put_item(Item={
        "PK": f"ORDER#{order_id}",
        "orderId": order_id,
        "customer": customer,
        "item": item,
        "status": "ORDERED",
        "progress": "0%",
        "timestamp": timestamp,
    })
    return order_id

def event_senden(source, detail_type, detail):
    """Legt ein neues Event auf den EventBridge Bus."""
    eventbridge.put_events(Entries=[{
        "Source": source,
        "DetailType": detail_type,
        "Detail": json.dumps(detail),
        "EventBusName": BUS_NAME,
    }])

def alle_bestellungen_laden():
    """Liest alle Bestellungen aus DynamoDB (für das Dashboard)."""
    result = db_table.scan(
        FilterExpression="begins_with(PK, :prefix)",
        ExpressionAttributeValues={":prefix": "ORDER#"},
    )
    return result.get("Items", [])

def html_response(html):
    """Gibt eine HTML-Seite als API Gateway Response zurück."""
    return {"statusCode": 200, "headers": {"Content-Type": "text/html"}, "body": html}

def json_response(data):
    """Gibt JSON als API Gateway Response zurück (mit CORS)."""
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
        "body": json.dumps(data, default=str),
    }

# ── HANDLER ───────────────────────────────────────────────────────────────────

def lambda_handler(event, context):
    """Zentraler Router für alle HTTP-Anfragen.
    Bedient 4 Routen: Bestellformular, Dashboard, Bestellung aufgeben, alle Bestellungen."""

    method = event.get("httpMethod", "GET")
    path = event.get("path", "/")

    # Seiten ausliefern
    if method == "GET" and path.endswith("/dashboard"):
        return html_response(DASHBOARD_HTML)

    if method == "GET" and path.endswith("/orders"):
        return json_response(alle_bestellungen_laden())

    # Neue Bestellung entgegennehmen
    if method == "POST" and path.endswith("/orders"):
        body = json.loads(event.get("body", "{}"))
        customer = body.get("customer", "Gast")
        item = body.get("item", "Unbekannt")
        chat_id = body.get("chatId")

        # 1. In Datenbank speichern
        order_id = bestellung_speichern(customer, item, chat_id)

        # 2. Event an die Küche senden
        detail = {"orderId": order_id, "customer": customer, "item": item}
        if chat_id:
            detail["chatId"] = str(chat_id)
        event_senden("restaurant.orders", "NewOrderPlaced", detail)

        return json_response({"message": "Bestellung empfangen!", "orderId": order_id, "item": item})

    # Startseite (Bestellformular)
    return html_response(ORDER_FORM_HTML)
