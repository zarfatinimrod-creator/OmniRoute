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

### בוקר (06:03 UTC)
- סנכרון: merge-tree יצא 0.
- `cycle --book crypto` (rc 0): decided_now true. היום של 12-28 נבנה מ-24 נרות שעתיים: `השורה היומית של 2026-12-28 ב-Yahoo ריקה - היום נבנה מ-24 נרות שעתיים של Yahoo (close BTC-USD 48,964.55)`.
  - החלטה 2026-12-28: risk_off, ‏rebalance false, בלי יעדים. התיק נשאר במזומן, equity ‏93,819.73 (-6.18%).
  - אותה ריצה סימנה סגירה מתוקנת: הסגירה שעליה התקבלה ההחלטה של 12-27 (נבנתה מנרות שעתיים) שונתה ב-‎+15.7bp, והסף הוא 5bp (backlog 70). ההחלטה לא השתנתה.
- `summary --book crypto --send`: exit 3, לא נמסר. `[notify] ntfy failed: HTTP 429 code 42908 - daily message quota reached` (backlog 88, הבוקר השלישי ברצף).
  - urgent: `2 skipped runs in 24 h (last: null_value)`. אלה ריצות 00:12 ו-01:07 שדולגו.
  - נשלח ב-PushNotification ב-06:04 UTC (08:04 שעון ישראל), עם 'כסף נייר' ו'אין יתרון מוכח' (dsr ‏0.2938).
  - `summary --ack 2026-12-29T01:07:56+00:00`: acked 2.
- דשבורד: dataset גרסה 292, ה-blob הקודם נמחק, ורשימת data/users ריקה.
- `postmortem`: pending 0.

## קבצים ששונו
- `state/*` (ריצת הקריפטו)
- `state/backlog.md` (פריטים 71(g) ו-88)
- הלוג הזה

## החלטות
- אין התערבות. אין PushNotification בלילה. בבוקר נשלח הסיכום ב-PushNotification, כי ntfy סירב.

## כשלים בדרך
- השורה היומית של Yahoo ל-12-28 חסרה (backlog 71). זה לא כשל של הבוט: הוא נכשל סגור, כמו שכתוב.

## אימות
- `verify` 0 (פעמיים), `cycle` 0 (שלוש פעמים), `summary` 3 ואחריו PushNotification, `ack` 2.

## עבודה ידנית חוזרת → לאוטומציה
- backlog 71: מקור יומי שני ל-BTC/ETH.

## בזבוז טוקנים
- נמוך.
