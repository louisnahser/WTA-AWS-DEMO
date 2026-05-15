import json
import os
import time

import boto3

# ── INITIALISIERUNG ───────────────────────────────────────────────────────────

dynamodb = boto3.resource("dynamodb")
eventbridge = boto3.client("events")

TABLE_NAME = os.environ["TABLE_NAME"]
BUS_NAME = os.environ["BUS_NAME"]

db_table = dynamodb.Table(TABLE_NAME)


# ── HELPER ────────────────────────────────────────────────────────────────────

def status_aktualisieren(order_id, status, progress):
    """Schreibt Status und Fortschritt einer Bestellung in DynamoDB."""
    db_table.update_item(
        Key={"PK": f"ORDER#{order_id}"},
        UpdateExpression="SET #s = :s, progress = :p",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":s": status, ":p": progress},
    )

def event_senden(detail):
    """Legt ein OrderReady-Event auf den EventBridge Bus."""
    eventbridge.put_events(Entries=[{
        "Source": "restaurant.kitchen",
        "DetailType": "OrderReady",
        "Detail": json.dumps(detail),
        "EventBusName": BUS_NAME,
    }])

# ── HANDLER ───────────────────────────────────────────────────────────────────

def lambda_handler(event, context):
    """Wird von EventBridge bei NewOrderPlaced ausgelöst.
    Simuliert 15s Kochen mit Status-Updates und feuert dann OrderReady."""

    bestellung = event["detail"]
    order_id = bestellung["orderId"]
    item = bestellung.get("item", "Essen")
    customer = bestellung.get("customer", "Gast")
    chat_id = bestellung.get("chatId")

    # 15 Sekunden Kochen in 3 Schritten à 5 Sekunden
    status_aktualisieren(order_id, "PREPARING", "33%")
    time.sleep(5)

    status_aktualisieren(order_id, "PREPARING", "66%")
    time.sleep(5)

    time.sleep(5)
    status_aktualisieren(order_id, "READY", "100%")

    # Bestellung ist fertig → Notification Service informieren
    detail = {"orderId": order_id, "customer": customer, "item": item}
    if chat_id:
        detail["chatId"] = chat_id
    event_senden(detail)
