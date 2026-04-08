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

def bestellstatus_aktualisieren(order_id, fortschritt, status):
    """Schreibt den aktuellen Koch-Fortschritt in die Datenbank."""
    db_table.update_item(
        Key={"PK": f"ORDER#{order_id}"},
        UpdateExpression="SET #st = :s, progress = :p",
        ExpressionAttributeNames={"#st": "status"},
        ExpressionAttributeValues={":s": status, ":p": fortschritt},
    )


def event_senden(source, detail_type, detail):
    """Legt ein neues Event auf den EventBridge Bus."""
    eventbridge.put_events(Entries=[{
        "Source": source,
        "DetailType": detail_type,
        "Detail": json.dumps(detail),
        "EventBusName": BUS_NAME,
    }])


# ── HANDLER ───────────────────────────────────────────────────────────────────

def lambda_handler(event, context):
    """Wird von EventBridge ausgelöst wenn eine neue Bestellung eingeht.
    Simuliert 15 Sekunden Kochen und informiert dann den Notification-Service."""

    bestellung = event["detail"]
    order_id = bestellung["orderId"]
    item = bestellung["item"]
    chat_id = bestellung.get("chatId")

    # 1. Kochen simulieren (3 Stufen à 5 Sekunden)
    kochschritte = [("33%", "PREPARING"), ("66%", "PREPARING"), ("100%", "READY")]

    for fortschritt, status in kochschritte:
        time.sleep(5)
        bestellstatus_aktualisieren(order_id, fortschritt, status)

    # 2. Küche meldet: Essen ist fertig!
    event_senden("restaurant.kitchen", "OrderReady", {
        "orderId": order_id,
        "item": item,
        "chatId": chat_id,
        "message": f"Deine Bestellung ({item}) ist fertig!",
    })
