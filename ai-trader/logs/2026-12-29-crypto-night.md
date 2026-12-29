# 2026-12-29 - לילה קריפטו (cycle)

## הבקשה
משימות הלילה של תיק הקריפטו (נייר): החלטה ב-00:12 UTC, מילוי ב-01:07, סיכום בוקר ב-06:03.

## מה נעשה
### החלטה (00:12 UTC)
- סנכרון: merge-tree יצא 0 וה-merge עבר.
- `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): decided_now false. השורה היומית של 2026-12-28 חסרה, והבנייה מנרות שעתיים נדחתה: `[cycle] backlog 71: no hourly rebuild of 2026-12-28 - BTC-USD null_value (1 tries, 0.1 s)` (stdout). ה-event: אין החלטה בריצה הזו, ריצה מאוחרת תנסה שוב.
  - regime risk_off, ההחלטה של 12-27 כבר executed בלי יעדים. התיק במזומן, equity ‏93,819.73 (-6.18%), ‏normal.
  - ההתראה של הריצה נכנסה לתור בגלל שעות השקט.
- אין כניסות שממתינות, ולכן לא נקראו חדשות ואין veto או shrink.
- backlog 71(g): המקרה ה-13 ב-23 לילות. נוספה שורה.

### מילוי (01:07 UTC)
- סנכרון: merge-tree יצא 0. `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): אין מילויים, ואין fill_source. אין הזמנה ממתינה, כי ההחלטה של 12-27 כבר executed בלי יעדים.
  - הבנייה של 12-28 נדחתה שוב: `[cycle] backlog 71: no hourly rebuild of 2026-12-28 - BTC-USD null_value (1 tries, 0.1 s)`.
  - equity ‏93,819.73, risk_off. ריצת הבוקר (06:03) תנסה שוב.

## קבצים ששונו
- `state/*` (ריצת הקריפטו)
- `state/backlog.md` (פריט 71(g))
- הלוג הזה

## החלטות
- אין התערבות. אין PushNotification בלילה.

## כשלים בדרך
- השורה היומית של Yahoo ל-12-28 חסרה (backlog 71). זה לא כשל של הבוט: הוא נכשל סגור, כמו שכתוב.

## אימות
- `verify` 0, `cycle` 0.

## עבודה ידנית חוזרת → לאוטומציה
- backlog 71: מקור יומי שני ל-BTC/ETH.

## בזבוז טוקנים
- נמוך.
