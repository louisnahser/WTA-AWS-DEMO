# Restaurant Live Demo — Design Spec

## Konzept

Studenten scannen QR-Code → bestellen auf dem Handy → Beamer zeigt Live-Dashboard mit allen Bestellungen → Status wandert von BESTELLT → IN ZUBEREITUNG → FERTIG → Optional Telegram-Push.

## Architektur

```
Studenten-Handy (QR → Webformular)
        ↓ POST /orders
   API Gateway
        ↓
  OrderManager Lambda  →  DynamoDB (speichern)
        ↓
  EventBridge ("NewOrderPlaced")
        ↓
  KitchenService Lambda (3x sleep(5) = 15s, Status-Updates in DB)
        ↓
  EventBridge ("OrderReady")
        ↓
  NotificationService Lambda → Telegram DM (optional)

Dashboard (Beamer):
  GET /orders (alle 2s Polling) ← API Gateway ← OrderManager Lambda ← DynamoDB Scan
  
Bestellformular (Handy):
  GET /  → statisches HTML vom API Gateway
```

## AWS Services

1. **API Gateway** — HTTP Endpunkte (`/`, `/orders`, `/dashboard`)
2. **Lambda** (3 Funktionen) — OrderManager, KitchenService, NotificationService
3. **DynamoDB** — Bestellungen speichern
4. **EventBridge** — Asynchrone Kommunikation zwischen Services
5. **Telegram API** — Push-Notification (extern, optional)

## Endpoints

| Methode | Pfad | Zweck |
|---------|------|-------|
| GET | `/` | Bestellformular (HTML) |
| POST | `/orders` | Bestellung aufgeben |
| GET | `/orders` | Alle Bestellungen (JSON, fürs Dashboard) |
| GET | `/dashboard` | Live-Dashboard (HTML) |

## Änderungen vs. aktueller Stand

### Entfernt
- Telegram Webhook Lambda (kompletter State-Machine-Wizard)
- `/orders/{orderId}` Einzelabfrage
- 250 Zeilen Kommentare in template.yaml
- `samconfig.toml` (doppelte Config)

### Neu
- Bestellformular HTML (GET `/`)
- Dashboard HTML (GET `/dashboard`)
- `GET /orders` Endpunkt (DynamoDB Scan, alle Bestellungen)

### Geändert
- KitchenService: 60s → 15s (3 Stufen à 5s)
- OrderManager: neuer GET-all-orders Handler + HTML-Auslieferung

## Frontend

### Bestellformular (Handy)
- Name-Input, Gericht-Dropdown (5 Gerichte), optional Telegram Chat-ID
- Submit-Button, Bestätigungs-Feedback
- Vanilla HTML/CSS/JS, kein Framework
- Mobile-optimiert

### Dashboard (Beamer)
- Tabelle mit allen Bestellungen: Name, Gericht, Status, Zeitstempel
- Pollt `/orders` alle 2 Sekunden
- Statusfarben: gelb=BESTELLT, orange=IN ZUBEREITUNG, grün=FERTIG
- Vanilla HTML/CSS/JS, kein Framework

## Demo-Flow (5 Minuten)

1. template.yaml zeigen (~80 Zeilen)
2. Deploy ist vorher erledigt
3. Dashboard auf Beamer öffnen
4. QR-Code zeigen → Studenten scannen und bestellen
5. Dashboard zeigt live alle Bestellungen
6. Status wandert: BESTELLT → IN ZUBEREITUNG → FERTIG
7. Optional: Telegram-Push für die mit Chat-ID
8. `sam delete` — alles weg, keine Kosten

## Constraints

- 30 Studenten gleichzeitig
- Polling (kein WebSocket) — reicht für 30 Leute
- Alles in einer SAM-Template, ein Deploy
- Kein externer Build-Step fürs Frontend
