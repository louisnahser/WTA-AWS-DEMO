# Restaurant Live Demo — Cheatsheet

## Vor der Demo

**1. Bauen und Deployen:**
```bash
sam build && sam deploy --guided
```
Bei `TelegramBotToken` den Token vom BotFather eingeben (oder Enter fuer "dummy").

**2. URLs rauskopieren:**
```bash
sam list endpoints --stack-name restaurant-demo
```

**3. QR-Code erstellen:**
Die Bestellformular-URL (endet auf `/Prod/`) als QR-Code generieren (z.B. qr-code-generator.com).

---

## Live Demo (5 Min)

**1. Dashboard oeffnen**
Die Dashboard-URL (endet auf `/Prod/dashboard`) im Browser auf dem Beamer oeffnen.

**2. QR-Code zeigen**
"Scannt den Code und bestellt euch was!"

**3. Beobachten**
- Bestellungen erscheinen live auf dem Dashboard
- Status wandert: ORDERED -> PREPARING -> READY (15 Sekunden)
- Wer seine Telegram Chat-ID eingegeben hat, bekommt eine Push-Nachricht

**4. Erklaeren**
"Was ihr gerade gesehen habt: Euer Handy hat einen HTTP Request an API Gateway geschickt.
Eine Lambda-Funktion hat die Bestellung in DynamoDB gespeichert und ein Event auf den EventBridge Bus gelegt.
Eine zweite Lambda hat das Event empfangen und das Kochen simuliert.
Eine dritte Lambda hat die Telegram-Nachricht rausgeschickt.
Drei unabhaengige Services, die nur ueber Events kommunizieren — das ist Event-Driven Architecture."

---

## Nach der Demo

```bash
sam delete
```
Zweimal `y` bestätigen. Fertig, keine Kosten.
