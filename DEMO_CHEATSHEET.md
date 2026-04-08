# 🎬 AWS Serverless Restaurant Demo - Cheatsheet

Dieses Cheatsheet enthält exakt die Befehle, die du für die Live-Demo brauchst. Du kannst sie dir einfach der Reihe nach ins Terminal kopieren!

---

### 1. Vorbereitung und Deployment (Vor der Demo)
Bevor du die Demo startest, musst du sicherstellen, dass dein Code frisch gebaut und in die AWS Cloud hochgeladen wurde.

**Bauen der Applikation:**
```bash
sam build
```

**Hochladen in die Cloud:**
*(Hinweis: Bei der Frage nach `Parameter Handynummer` deine Nummer im Format `+491701234567` angeben! Bei `OrderManagerFunction has no authentication...` zwingend ein `y` eintippen.)*
```bash
sam deploy --guided
```

---

### 2. URL ausgeben lassen (Start der Demo)
Um den Zuschauern zu zeigen, welche Live-URL AWS generiert hat:
```bash
sam list endpoints --stack-name restaurant-demo
```
*(Die URL aus der Spalte "Cloud Endpoints" kopieren. Ersetze in den folgenden Befehlen `DEINE_API_URL` damit!)*

---

### 3. Der "WOW-Moment": Eine Bestellung aufgeben
Mit diesem Befehl simulierst du einen Benutzer, der in der App auf "Bestellen" drückt. 
**(Tipp: Halt direkt dein Handy hoch, 1-2 Sekunden nach Absenden des Befehls kommt die SMS an!)**

```bash
curl -X POST DEINE_API_URL/orders \
     -H "Content-Type: application/json" \
     -d '{"customer": "Louis", "item": "Pizza Salami XXL"}'
```
*(Das Terminal gibt dir eine `orderId` zurück. Kopiere sie für Schritt 4)*

---

### 4. Status-Abfrage zeigen (Datenbank ist aktualisiert)
Zeige dem Publikum, dass innerhalb von Sekundenbruchteilen die Küche das Event abgearbeitet und die Datenbank auf `READY` gesetzt hat:

```bash
curl -X GET DEINE_API_URL/orders/HIER_DIE_ORDER_ID_EINTRAGEN
```
*(Die Ausgabe wird zeigen: `"status": "READY"`, was beweist, dass der KitchenService erfolgreich im Hintergrund lief!)*

---

### 5. Aufräumen (Nach der Demo)
Ganz wichtig, damit dir langfristig keine Kosten entstehen! Das reißt die komplette Infrastruktur rückstandslos wieder in AWS ab:
```bash
sam delete
```
*(Zweimal hintereinander mit `y` für Yes bestätigen.)*
