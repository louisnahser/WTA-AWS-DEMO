import json
import os
import boto3
import time

# ── INIT AWS CLIENTS ──────────────────────────────────────────────────────────
dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

TABLE_NAME = os.environ.get('TABLE_NAME')
BUS_NAME = os.environ.get('BUS_NAME')

db_table = dynamodb.Table(TABLE_NAME)


# ═════════════════════════════════════════════════════════════════════════════
#  DATABASE HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def update_order_status_in_db(order_id: str, progress: str, status: str) -> None:
    """Aktualisiert den Koch-Fortschritt in der Datenbank."""
    db_table.update_item(
        Key={'PK': f"ORDER#{order_id}"},
        UpdateExpression='SET #st = :st_val, progress = :p_val',
        ExpressionAttributeNames={'#st': 'status'},
        ExpressionAttributeValues={':st_val': status, ':p_val': progress}
    )


# ═════════════════════════════════════════════════════════════════════════════
#  EVENT BUS HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def notify_waiter_via_eventbridge(order_id: str, chat_id: str, item: str) -> None:
    """Informiert den Notification-Service, dass das Essen abholbereit ist."""
    eventbridge.put_events(
        Entries=[
            {
                'Source': 'restaurant.kitchen',
                'DetailType': 'OrderReady',
                'Detail': json.dumps({
                    'orderId': order_id,
                    'item': item,
                    'chatId': chat_id,
                    'message': f'Deine Bestellung ({item}) ist jetzt fertig!'
                }),
                'EventBusName': BUS_NAME,
            }
        ]
    )


# ═════════════════════════════════════════════════════════════════════════════
#  BUSINESS LOGIC & WORKFLOW ROUTING
# ═════════════════════════════════════════════════════════════════════════════

def simulate_cooking(order_id: str) -> None:
    """Simuliert den 60-sekündigen Kochprozess mit stufenweisen Updates."""
    progress_steps = ['25%', '50%', '75%', '100%']
    
    for step in progress_steps:
        time.sleep(15)
        status_value = 'READY' if step == '100%' else 'PREPARING'
        
        update_order_status_in_db(order_id, progress=step, status=status_value)
        print(f"[KITCHEN] {order_id} progress: {step}")


def lambda_handler(event, context):
    detail = event['detail']
    order_id = detail['orderId']
    item = detail['item']
    chat_id = detail.get('chatId')

    print(f"[KITCHEN] Starting preparation for order {order_id} ({item})")

    # 1. Kochen inkl. Status-Updates
    simulate_cooking(order_id)
    
    print(f"[KITCHEN] Order {order_id} is ready!")

    # 2. Entkoppelte Benachrichtigung auslösen
    notify_waiter_via_eventbridge(order_id, chat_id, item)

    return True
