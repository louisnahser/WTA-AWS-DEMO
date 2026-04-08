import json
import os
import boto3
import uuid

# ── INIT ─────────────────────────────────────────────────────

dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

table_name = os.environ.get('TABLE_NAME')
bus_name = os.environ.get('BUS_NAME')
table = dynamodb.Table(table_name)

# ── HANDLER ──────────────────────────────────────────────────

def lambda_handler(event, context):
    http_method = event.get('httpMethod', 'POST')

    if http_method == 'GET':
        return handle_get(event)
    else:
        return handle_post(event)

# ── HELPER ────────────────────────────────────────────────────

def handle_post(event):
    """Neue Bestellung aufgeben: POST /orders"""
    # 1. Payload aus der API auslesen
    body = json.loads(event.get('body', '{}'))
    customer = body.get('customer', 'Unbekannt')
    category = body.get('category', 'UNKNOWN') # z.B. "PIZZA" oder "THAI"
    item = body.get('item', 'Irgendwas')

    order_id = str(uuid.uuid4())

    # 2. In DynamoDB speichern (Sicherung des Zustands)
    table.put_item(
        Item={
            'orderId': order_id,
            'customer': customer,
            'category': category,
            'item': item,
            'status': 'PREPARING'
        }
    )

    # 3. Event an EventBridge senden (Die Magie der Entkopplung)
    eventbridge.put_events(
        Entries=[
            {
                'Source': 'restaurant.orders',
                'DetailType': 'NewOrderPlaced',
                'Detail': json.dumps({
                    'orderId': order_id,
                    'category': category,
                    'item': item
                }),
                'EventBusName': bus_name
            }
        ]
    )

    return {
        "statusCode": 200,
        "body": json.dumps({"message": "Bestellung empfangen!", "orderId": order_id})
    }

def handle_get(event):
    """Bestellung abrufen: GET /orders/{orderId}"""
    order_id = event.get('pathParameters', {}).get('orderId')

    if not order_id:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "orderId fehlt in der URL"})
        }

    result = table.get_item(Key={'orderId': order_id})
    item = result.get('Item')

    if not item:
        return {
            "statusCode": 404,
            "body": json.dumps({"error": f"Bestellung {order_id} nicht gefunden"})
        }

    return {
        "statusCode": 200,
        "body": json.dumps(item)
    }