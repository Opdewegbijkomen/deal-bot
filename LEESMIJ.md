# Deal-bot – zo zet je hem aan (Telegram)

De bot kijkt elke 30 minuten naar nieuwe deals op Pepper.com en stuurt
prijsfouten en deals op jouw producten naar je Telegram.

## 1. Telegram-bot maken (2 minuten, kan op je telefoon)
1. Zoek in Telegram naar **@BotFather** (met blauw vinkje) en tik **Start**.
2. Stuur `/newbot`.
3. Geef een naam, bijv. `Mijn Deals`.
4. Geef een gebruikersnaam die eindigt op `bot`, bijv. `mijn_deals_123_bot`.
5. BotFather stuurt een **token** (lange code zoals `123456:ABC-...`).
   Bewaar die en deel hem met niemand, ook niet in een chat.
6. Tik op de link naar je nieuwe bot en tik **Start**. (Anders mag hij je geen berichten sturen.)

## 2. Je chat-ID opzoeken
1. Zoek in Telegram naar **@userinfobot** en tik **Start**.
2. Hij stuurt je **Id**, een getal zoals `123456789`. Dat is je chat-ID.

## 3. GitHub klaarzetten
1. Maak een gratis account op github.com.
2. Klik **New repository**, geef hem een naam (bijv. `deal-bot`) en kies **Public**.
   (Public is gratis zonder limiet. Je token blijft geheim, want die zet je als secret.)
3. Klik **uploading an existing file** en upload `deal_bot.py` en `config.json`.
4. Klik **Add file → Create new file**, typ als naam
   `.github/workflows/deal-bot.yml` en plak de inhoud van dat bestand erin.

## 4. Geheimen toevoegen
In je repository: **Settings → Secrets and variables → Actions → New repository secret**.
Maak er twee:
- Naam `TELEGRAM_TOKEN`, waarde: de token van BotFather
- Naam `TELEGRAM_CHAT_ID`, waarde: het getal van @userinfobot

## 5. Starten
1. Ga naar het tabblad **Actions** en zet workflows aan als daarom gevraagd wordt.
2. Klik **Deal-bot → Run workflow**.
3. Je krijgt in Telegram: "✅ Deal-bot is actief!". Daarna draait hij vanzelf elke 30 minuten.

## Zoekwoorden aanpassen
Open `config.json` op GitHub, klik op het potloodje en pas de lijst `producten` aan.
Een woord telt alleen als los woord: `tv` matcht "Samsung TV", maar niet "tvshow".

(Wil je later toch Discord? Voeg dan het secret `DISCORD_WEBHOOK` toe, dan stuurt hij naar allebei.)
