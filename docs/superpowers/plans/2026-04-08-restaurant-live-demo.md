# Restaurant Live Demo — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform the existing serverless restaurant demo into an interactive live demo where 30 students order via QR-code/web form and a dashboard shows all orders in real-time.

**Architecture:** API Gateway serves two HTML pages (order form + dashboard) and a REST API. OrderManager Lambda handles all HTTP routes. KitchenService Lambda processes orders via EventBridge with 15s cooking simulation. NotificationService Lambda sends optional Telegram notifications. DynamoDB stores all orders. Dashboard polls GET /orders every 2 seconds.

**Tech Stack:** Python 3.11, AWS SAM/CloudFormation, vanilla HTML/CSS/JS (inline in Lambda responses), DynamoDB, EventBridge, Telegram Bot API.

---

## File Structure

| File | Action | Responsibility |
|------|--------|----------------|
| `template.yaml` | Rewrite | SAM template — 3 Lambdas, DynamoDB, EventBridge, API Gateway (clean, no comments) |
| `order_manager/order_manager.py` | Rewrite | HTTP router: GET `/` (order form HTML), GET `/dashboard` (dashboard HTML), POST `/orders` (create order), GET `/orders` (list all orders JSON) |
| `kitchen_service/kitchen_service.py` | Modify | Reduce cooking time to 15s (3 stages x 5s) |
| `notification_service/notification_service.py` | Keep as-is | Telegram DM on OrderReady event |
| `samconfig.yaml` | Keep as-is | SAM deploy config |
| `DEMO_CHEATSHEET.md` | Rewrite | Updated demo instructions |
| `telegram_webhook/` | Delete | No longer needed |
| `samconfig.toml` | Delete | Duplicate config |
| `order_manager/__init__.py` | Delete | Unnecessary |
| `__init__.py` | Delete | Unnecessary |
| `events/` | Delete | Test events no longer needed |

---

### Task 1: Clean up — Remove unnecessary files

**Files:**
- Delete: `telegram_webhook/telegram_webhook.py`
- Delete: `telegram_webhook/requirements.txt`
- Delete: `samconfig.toml`
- Delete: `order_manager/__init__.py`
- Delete: `__init__.py`
- Delete: `events/pizza_event.json`
- Delete: `events/thai_event.json`

- [ ] **Step 1: Delete files**

```bash
rm -rf telegram_webhook/
rm -f samconfig.toml
rm -f order_manager/__init__.py
rm -f __init__.py
rm -rf events/
```

- [ ] **Step 2: Commit**

```bash
git add -A
git commit -m "chore: remove telegram webhook, duplicate config, and test events"
```

---

### Task 2: Rewrite template.yaml — Clean SAM template

**Files:**
- Rewrite: `template.yaml`

- [ ] **Step 1: Replace template.yaml with clean version**

```yaml
AWSTemplateFormatVersion: "2010-09-09"
Transform: AWS::Serverless-2016-10-31
Description: Restaurant Live Demo – Serverless Event-Driven Architecture

Parameters:
  Umgebung:
    Type: String
    Default: dev
    AllowedValues: [dev, prod]
  TelegramBotToken:
    Type: String
    Default: "dummy"
    Description: Telegram Bot Token (vom BotFather)

Globals:
  Function:
    Runtime: python3.11
    MemorySize: 128
    Timeout: 10

Resources:

  # ── Datenbank ──
  RestaurantAppTable:
    Type: AWS::Serverless::SimpleTable
    Properties:
      TableName: !Sub "RestaurantApp-${Umgebung}"
      PrimaryKey:
        Name: PK
        Type: String

  # ── Event Bus ──
  OrderEventBus:
    Type: AWS::Events::EventBus
    Properties:
      Name: !Sub "RestaurantOrderBus-${Umgebung}"

  # ── Order Manager (REST API + HTML Pages) ──
  OrderManagerFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: order_manager/
      Handler: order_manager.lambda_handler
      Environment:
        Variables:
          TABLE_NAME: !Ref RestaurantAppTable
          BUS_NAME: !Ref OrderEventBus
      Policies:
        - Statement:
            - Effect: Allow
              Action:
                - dynamodb:GetItem
                - dynamodb:PutItem
                - dynamodb:Scan
              Resource: !GetAtt RestaurantAppTable.Arn
        - EventBridgePutEventsPolicy:
            EventBusName: !Ref OrderEventBus
      Events:
        Startseite:
          Type: Api
          Properties:
            Path: /
            Method: get
        Dashboard:
          Type: Api
          Properties:
            Path: /dashboard
            Method: get
        BestellungAufgeben:
          Type: Api
          Properties:
            Path: /orders
            Method: post
        AlleBestellungen:
          Type: Api
          Properties:
            Path: /orders
            Method: get

  # ── Kitchen Service (EventBridge → Lambda) ──
  KitchenServiceFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: kitchen_service/
      Handler: kitchen_service.lambda_handler
      Timeout: 30
      Environment:
        Variables:
          TABLE_NAME: !Ref RestaurantAppTable
          BUS_NAME: !Ref OrderEventBus
      Policies:
        - Statement:
            - Effect: Allow
              Action:
                - dynamodb:UpdateItem
              Resource: !GetAtt RestaurantAppTable.Arn
        - EventBridgePutEventsPolicy:
            EventBusName: !Ref OrderEventBus
      Events:
        KitchenRule:
          Type: EventBridgeRule
          Properties:
            EventBusName: !Ref OrderEventBus
            Pattern:
              source: ["restaurant.orders"]
              detail-type: ["NewOrderPlaced"]

  # ── Notification Service (EventBridge → Lambda → Telegram) ──
  NotificationServiceFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: notification_service/
      Handler: notification_service.lambda_handler
      Environment:
        Variables:
          TELEGRAM_BOT_TOKEN: !Ref TelegramBotToken
      Events:
        NotificationRule:
          Type: EventBridgeRule
          Properties:
            EventBusName: !Ref OrderEventBus
            Pattern:
              source: ["restaurant.kitchen"]
              detail-type: ["OrderReady"]

Outputs:
  ApiUrl:
    Description: "API Base URL"
    Value: !Sub "https://${ServerlessRestApi}.execute-api.${AWS::Region}.amazonaws.com/Prod"
  Bestellformular:
    Description: "Bestellformular URL (QR-Code hiervon erstellen!)"
    Value: !Sub "https://${ServerlessRestApi}.execute-api.${AWS::Region}.amazonaws.com/Prod/"
  Dashboard:
    Description: "Live Dashboard URL (Beamer)"
    Value: !Sub "https://${ServerlessRestApi}.execute-api.${AWS::Region}.amazonaws.com/Prod/dashboard"
```

- [ ] **Step 2: Verify template is valid**

Run: `cd /Users/louisnahser/Documents/WTA-AWS-DEMO && sam validate`
Expected: Template is valid

- [ ] **Step 3: Commit**

```bash
git add template.yaml
git commit -m "feat: rewrite template.yaml — clean 3-lambda architecture with HTML endpoints"
```

---

### Task 3: Rewrite OrderManager Lambda

**Files:**
- Rewrite: `order_manager/order_manager.py`

This is the biggest change. The OrderManager now handles 4 routes:
- `GET /` → returns order form HTML
- `GET /dashboard` → returns dashboard HTML  
- `POST /orders` → creates order, publishes event
- `GET /orders` → returns all orders as JSON

- [ ] **Step 1: Write the order form HTML**

The HTML is returned inline from the Lambda. Create the full order_manager.py with the form HTML as a Python string. The form has: Name input, Gericht dropdown (5 items), optional Telegram Chat-ID input, Submit button. Mobile-optimized. On submit, POST to `/Prod/orders` via fetch, show confirmation.

```python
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
        <h1>🍕 Bestellen</h1>
        <form id="orderForm">
            <label for="customer">Dein Name</label>
            <input type="text" id="customer" required placeholder="z.B. Max">

            <label for="item">Gericht</label>
            <select id="item" required>
                <option value="">Bitte wählen...</option>
                <option value="Pizza Margherita">🍕 Pizza Margherita</option>
                <option value="Pizza Salami">🍕 Pizza Salami</option>
                <option value="Pad Thai">🍜 Pad Thai</option>
                <option value="Green Curry">🍛 Green Curry</option>
                <option value="Burger Classic">🍔 Burger Classic</option>
            </select>

            <label for="chatId">Telegram Chat-ID (optional)</label>
            <input type="text" id="chatId" placeholder="Für Push-Benachrichtigung">
            <p class="hint">Schreib @userinfobot auf Telegram für deine ID</p>

            <button type="submit">Jetzt bestellen!</button>
        </form>
        <div id="result" class="success" style="display:none">
            <h2>✅ Bestellt!</h2>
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
                document.getElementById('resultMsg').textContent = data.item + ' ist unterwegs! 🎉';
            } catch (err) {
                btn.disabled = false;
                btn.textContent = 'Jetzt bestellen!';
                alert('Fehler: ' + err.message);
            }
        });
    </script>
</body>
</html>"""
```

- [ ] **Step 2: Write the dashboard HTML**

```python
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
        tr { transition: background 0.3s; }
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
    <h1>🍕 Restaurant Live</h1>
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
    <div id="empty" class="empty">Warte auf Bestellungen... 📱</div>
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
```

- [ ] **Step 3: Write the full order_manager.py**

The complete file with all 4 route handlers and the two HTML constants from steps 1 and 2:

```python
import json
import os
import uuid
from datetime import datetime, timezone

import boto3

dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

TABLE_NAME = os.environ['TABLE_NAME']
BUS_NAME = os.environ['BUS_NAME']

db_table = dynamodb.Table(TABLE_NAME)

# HTML constants (ORDER_FORM_HTML and DASHBOARD_HTML from steps 1-2)

def html_response(html):
    return {"statusCode": 200, "headers": {"Content-Type": "text/html"}, "body": html}


def handle_create_order(event):
    body = json.loads(event.get('body', '{}'))
    customer = body.get('customer', 'Gast')
    item = body.get('item', 'Unbekannt')
    chat_id = body.get('chatId')

    order_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    db_table.put_item(Item={
        'PK': f"ORDER#{order_id}",
        'orderId': order_id,
        'customer': customer,
        'item': item,
        'status': 'ORDERED',
        'progress': '0%',
        'timestamp': timestamp,
    })

    event_detail = {
        'orderId': order_id,
        'customer': customer,
        'item': item,
    }
    if chat_id:
        event_detail['chatId'] = str(chat_id)

    eventbridge.put_events(Entries=[{
        'Source': 'restaurant.orders',
        'DetailType': 'NewOrderPlaced',
        'Detail': json.dumps(event_detail),
        'EventBusName': BUS_NAME,
    }])

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
        "body": json.dumps({"message": "Bestellung empfangen!", "orderId": order_id, "item": item})
    }


def handle_list_orders():
    result = db_table.scan(
        FilterExpression='begins_with(PK, :prefix)',
        ExpressionAttributeValues={':prefix': 'ORDER#'}
    )
    orders = result.get('Items', [])
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
        "body": json.dumps(orders, default=str)
    }


def lambda_handler(event, context):
    method = event.get('httpMethod', 'GET')
    path = event.get('path', '/')

    if method == 'GET' and path.endswith('/dashboard'):
        return html_response(DASHBOARD_HTML)
    if method == 'GET' and path.endswith('/orders'):
        return handle_list_orders()
    if method == 'POST' and path.endswith('/orders'):
        return handle_create_order(event)
    # Default: order form
    return html_response(ORDER_FORM_HTML)
```

- [ ] **Step 4: Commit**

```bash
git add order_manager/order_manager.py
git commit -m "feat: rewrite order manager — 4 routes with HTML form and dashboard"
```

---

### Task 4: Simplify KitchenService — 15 second cooking

**Files:**
- Modify: `kitchen_service/kitchen_service.py`

- [ ] **Step 1: Rewrite kitchen_service.py**

Change the cooking simulation from 60s (4x15s) to 15s (3x5s), and use the new `ORDERED` initial status:

```python
import json
import os
import time

import boto3

dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

TABLE_NAME = os.environ['TABLE_NAME']
BUS_NAME = os.environ['BUS_NAME']

db_table = dynamodb.Table(TABLE_NAME)


def update_order_status(order_id, progress, status):
    db_table.update_item(
        Key={'PK': f"ORDER#{order_id}"},
        UpdateExpression='SET #st = :s, progress = :p',
        ExpressionAttributeNames={'#st': 'status'},
        ExpressionAttributeValues={':s': status, ':p': progress}
    )


def lambda_handler(event, context):
    detail = event['detail']
    order_id = detail['orderId']
    item = detail['item']
    chat_id = detail.get('chatId')

    print(f"[KITCHEN] Preparing {order_id}: {item}")

    steps = [('33%', 'PREPARING'), ('66%', 'PREPARING'), ('100%', 'READY')]
    for progress, status in steps:
        time.sleep(5)
        update_order_status(order_id, progress, status)
        print(f"[KITCHEN] {order_id}: {progress}")

    print(f"[KITCHEN] {order_id} done!")

    eventbridge.put_events(Entries=[{
        'Source': 'restaurant.kitchen',
        'DetailType': 'OrderReady',
        'Detail': json.dumps({
            'orderId': order_id,
            'item': item,
            'chatId': chat_id,
            'message': f'Deine Bestellung ({item}) ist fertig!'
        }),
        'EventBusName': BUS_NAME,
    }])

    return True
```

- [ ] **Step 2: Commit**

```bash
git add kitchen_service/kitchen_service.py
git commit -m "feat: reduce cooking simulation to 15s (3 stages x 5s)"
```

---

### Task 5: Rewrite DEMO_CHEATSHEET.md

**Files:**
- Rewrite: `DEMO_CHEATSHEET.md`

- [ ] **Step 1: Write new cheatsheet**

```markdown
# 🎬 Restaurant Live Demo — Cheatsheet

## Vor der Demo

**1. Bauen & Deployen:**
```bash
sam build && sam deploy --guided
```
Bei `TelegramBotToken` den Token vom BotFather eingeben (oder Enter für "dummy").

**2. URLs rauskopieren:**
```bash
sam list endpoints --stack-name restaurant-demo
```

**3. QR-Code erstellen:**
Die Bestellformular-URL (endet auf `/Prod/`) als QR-Code generieren (z.B. qr-code-generator.com).

---

## Live Demo (5 Min)

**1. Dashboard öffnen**
Die Dashboard-URL (endet auf `/Prod/dashboard`) im Browser auf dem Beamer öffnen.

**2. QR-Code zeigen**
"Scannt den Code und bestellt euch was!"

**3. Beobachten**
- Bestellungen erscheinen live auf dem Dashboard
- Status wandert: ORDERED → PREPARING → READY (15 Sekunden)
- Wer seine Telegram Chat-ID eingegeben hat, bekommt eine Push-Nachricht

**4. Erklären**
"Was ihr gerade gesehen habt: Euer Handy hat einen HTTP Request an API Gateway geschickt.
Eine Lambda-Funktion hat die Bestellung in DynamoDB gespeichert und ein Event auf den EventBridge Bus gelegt.
Eine zweite Lambda hat das Event empfangen und das Kochen simuliert.
Eine dritte Lambda hat die Telegram-Nachricht rausgeschickt.
Drei unabhängige Services, die nur über Events kommunizieren — das ist Event-Driven Architecture."

---

## Nach der Demo

```bash
sam delete
```
Zweimal `y` bestätigen. Fertig, keine Kosten.
```

- [ ] **Step 2: Commit**

```bash
git add DEMO_CHEATSHEET.md
git commit -m "docs: rewrite demo cheatsheet for live dashboard flow"
```

---

### Task 6: Final cleanup and verification

**Files:**
- Verify all files are consistent

- [ ] **Step 1: Verify SAM build works**

Run: `cd /Users/louisnahser/Documents/WTA-AWS-DEMO && sam build`
Expected: Build Succeeded

- [ ] **Step 2: Verify template validates**

Run: `sam validate`
Expected: Template is valid

- [ ] **Step 3: Final commit if any fixes needed**

```bash
git add -A
git commit -m "chore: final cleanup"
```
