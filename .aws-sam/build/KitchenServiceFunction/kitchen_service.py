import json
import os
import boto3
import time

dynamodb = boto3.resource('dynamodb')
eventbridge = boto3.client('events')

table_name = os.environ.get('TABLE_NAME')
bus_name = os.environ.get('BUS_NAME')
table = dynamodb.Table(table_name)


def lambda_handler(event, context):
    detail = event['detail']
    order_id = detail['orderId']
    item = detail['item']
    category = detail.get('category', 'MEAL')
    chat_id = detail.get('chatId')  # passed through from the Telegram webhook

    print(f"[KITCHEN] Starting preparation for order {order_id} ({item})")

    # Simulate cooking: 4 steps × 15 s = 60 s total
    progress_steps = ['25%', '50%', '75%', '100%']
    for step in progress_steps:
        time.sleep(15)
        status_value = 'READY' if step == '100%' else 'PREPARING'

        table.update_item(
            Key={'orderId': order_id},
            UpdateExpression='SET #st = :st_val, progress = :p_val',
            ExpressionAttributeNames={'#st': 'status'},
            ExpressionAttributeValues={':st_val': status_value, ':p_val': step}
        )
        print(f"[KITCHEN] {order_id} progress: {step}")

    print(f"[KITCHEN] Order {order_id} is ready!")

    # Fire OrderReady event – include chatId so notification service knows where to send
    eventbridge.put_events(
        Entries=[
            {
                'Source': 'restaurant.kitchen',
                'DetailType': 'OrderReady',
                'Detail': json.dumps({
                    'orderId': order_id,
                    'item': item,
                    'chatId': chat_id,
                    'message': f'Deine Bestellung ({item}) ist jetzt fertig!',
                }),
                'EventBusName': bus_name,
            }
        ]
    )

    return True
