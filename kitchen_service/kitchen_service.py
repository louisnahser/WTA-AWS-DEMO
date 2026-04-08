import json
import os
import time

import boto3

dynamodb = boto3.resource("dynamodb")
eventbridge = boto3.client("events")

TABLE_NAME = os.environ["TABLE_NAME"]
BUS_NAME = os.environ["BUS_NAME"]

db_table = dynamodb.Table(TABLE_NAME)


def update_order_status(order_id, progress, status):
    db_table.update_item(
        Key={"PK": f"ORDER#{order_id}"},
        UpdateExpression="SET #st = :s, progress = :p",
        ExpressionAttributeNames={"#st": "status"},
        ExpressionAttributeValues={":s": status, ":p": progress},
    )


def lambda_handler(event, context):
    detail = event["detail"]
    order_id = detail["orderId"]
    item = detail["item"]
    chat_id = detail.get("chatId")

    print(f"[KITCHEN] Preparing {order_id}: {item}")

    steps = [("33%", "PREPARING"), ("66%", "PREPARING"), ("100%", "READY")]
    for progress, status in steps:
        time.sleep(5)
        update_order_status(order_id, progress, status)
        print(f"[KITCHEN] {order_id}: {progress}")

    print(f"[KITCHEN] {order_id} done!")

    eventbridge.put_events(Entries=[{
        "Source": "restaurant.kitchen",
        "DetailType": "OrderReady",
        "Detail": json.dumps({
            "orderId": order_id,
            "item": item,
            "chatId": chat_id,
            "message": f"Deine Bestellung ({item}) ist fertig!",
        }),
        "EventBusName": BUS_NAME,
    }])

    return True
