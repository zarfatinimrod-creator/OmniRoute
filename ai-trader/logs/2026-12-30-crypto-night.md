# 2026-12-30 - לילה קריפטו (cycle)

## הבקשה
משימות הלילה של תיק הקריפטו (נייר): החלטה ב-00:12 UTC, מילוי ב-01:07, סיכום בוקר ב-06:03.

## מה נעשה
### החלטה (00:12 UTC)
- סנכרון: merge-tree יצא 0 וה-merge עבר.
- `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): decided_now false. השורה היומית של 2026-12-29 חסרה, והבנייה מנרות שעתיים נדחתה: `[cycle] backlog 71: no hourly rebuild of 2026-12-29 - BTC-USD null_value (1 tries, 0.1 s)`.
  - ההחלטה של 12-28 כבר executed בלי יעדים. regime risk_off, התיק במזומן, equity ‏93,819.73 (-6.18%), normal.
  - ההתראה נכנסה לתור בגלל שעות השקט.
- אין כניסות שממתינות, ולכן לא נקראו חדשות ואין veto או shrink.
- backlog 71(g): המקרה ה-14 ב-24 לילות, הלילה השני ברצף. נוספה שורה.

### מילוי (01:07 UTC)
- סנכרון: merge-tree יצא 0. `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): אין מילויים ואין fill_source. אין הזמנה ממתינה, כי ההחלטה של 12-28 כבר executed בלי יעדים.
  - הבנייה של 12-29 נדחתה שוב (null_value). equity ‏93,819.73, ‏risk_off. ריצת הבוקר (06:03) תנסה שוב.

### בוקר (06:03 UTC)
- סנכרון: merge-tree יצא 0.
- `cycle --book crypto` (rc 0): decided_now true. היום של 12-29 נבנה מ-24 נרות שעתיים (close BTC-USD 48,029.25). החלטה 2026-12-29: risk_off, בלי יעדים. התיק נשאר במזומן, equity ‏93,819.73 (-6.18%).
- `summary --book crypto --send`: exit 3, לא נמסר (ntfy 429 code 42908, הבוקר הרביעי ברצף, backlog 88).
  - urgent: `2 skipped runs in 24 h (last: null_value)`. אלה ריצות 00:12 ו-01:07.
  - נשלח ב-PushNotification ב-06:04 UTC, עם 'כסף נייר' ו'אין יתרון מוכח' (dsr ‏0.2938).
  - `summary --ack 2026-12-30T01:07:54+00:00`: acked 2.
- משתני Telegram עדיין לא מוגדרים בקונטיינר (נבדק ב-06:03).
- דשבורד: dataset גרסה 301, ה-blob הקודם נמחק, ורשימת data/users ריקה.
- `postmortem`: pending 0.

## קבצים ששונו
- `state/*`, ‏`state/backlog.md` (71(g), 88), הלוג הזה

## החלטות
- אין התערבות. אין PushNotification בלילה.

## כשלים בדרך
- השורה היומית של Yahoo חסרה (backlog 71). הבוט נכשל סגור, כמו שכתוב.

## אימות
- `verify` 0 (פעמיים), ‏`cycle` 0 (שלוש פעמים), ‏`summary` 3 ואחריו PushNotification, ‏`ack` 2.

## עבודה ידנית חוזרת → לאוטומציה
- backlog 71: מקור יומי שני ל-BTC/ETH.

## בזבוז טוקנים
- נמוך.
