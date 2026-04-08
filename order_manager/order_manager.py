import json
import os
import boto3
import uuid

# ── INIT AWS CLIENTS ──────────────────────────────────────────────────────────
dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

TABLE_NAME = os.environ.get('TABLE_NAME')
BUS_NAME = os.environ.get('BUS_NAME')

db_table = dynamodb.Table(TABLE_NAME)


# ═════════════════════════════════════════════════════════════════════════════
#  DATABASE HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def save_new_order(customer: str, category: str, item: str) -> str:
    """Archiviert eine neue REST-API Bestellung im Single-Table Design."""
    order_id = str(uuid.uuid4())
    db_table.put_item(
        Item={
            'PK': f"ORDER#{order_id}",
            'orderId': order_id,
            'customer': customer,
            'category': category,
            'item': item,
            'status': 'PREPARING',
            'progress': '0%'
        }
    )
    return order_id


def get_order(order_id: str) -> dict:
    """Holt eine Bestellung via Partition Key (PK) aus der DB."""
    result = db_table.get_item(Key={'PK': f"ORDER#{order_id}"})
    return result.get('Item')


# ═════════════════════════════════════════════════════════════════════════════
#  EVENT BUS HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def publish_order_placed_event(order_id: str, category: str, item: str) -> None:
    """Sendet ein asynchrones Event zur weiteren Verarbeitung durch Kitchen Service."""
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
                'EventBusName': BUS_NAME
            }
        ]
    )


# ═════════════════════════════════════════════════════════════════════════════
#  ROUTERS
# ═════════════════════════════════════════════════════════════════════════════

def handle_post(event: dict) -> dict:
    """POST /orders - Erstellt eine neue Bestellung über das API Gateway."""
    body = json.loads(event.get('body', '{}'))
    customer = body.get('customer', 'Unbekannt')
    category = body.get('category', 'UNKNOWN')
    item = body.get('item', 'Irgendwas')

    # 1. DB Archivierung
    order_id = save_new_order(customer, category, item)

    # 2. Asynchrone Entkopplung
    publish_order_placed_event(order_id, category, item)

    return {
        "statusCode": 200,
        "body": json.dumps({"message": "Bestellung empfangen!", "orderId": order_id})
    }


def handle_get(event: dict) -> dict:
    """GET /orders/{orderId} - Ruft Bestelldetails ab."""
    order_id = event.get('pathParameters', {}).get('orderId')

    if not order_id:
        return {"statusCode": 400, "body": json.dumps({"error": "orderId fehlt in URL"})}

    order = get_order(order_id)
    if not order:
        return {"statusCode": 404, "body": json.dumps({"error": "Bestellung nicht gefunden"})}

    return {"statusCode": 200, "body": json.dumps(order)}


# ═════════════════════════════════════════════════════════════════════════════
#  LAMBDA HANDLER
# ═════════════════════════════════════════════════════════════════════════════

def lambda_handler(event, context):
    http_method = event.get('httpMethod', 'POST')
    if http_method == 'GET':
        return handle_get(event)
    return handle_post(event)