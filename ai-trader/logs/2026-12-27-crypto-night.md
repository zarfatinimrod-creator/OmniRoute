# 2026-12-27 - לילה קריפטו (cycle)

## הבקשה
משימות הלילה של תיק הקריפטו (נייר): החלטה ב-00:12 UTC, מילוי ב-01:07, סיכום בוקר ב-06:03.

## מה נעשה
### החלטה (00:12 UTC)
- סנכרון: קודם נשמר המצב, ואז merge-tree יצא 0 וה-merge עבר.
- `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): אין החלטה בריצה הזו. `[cycle] backlog 71: no hourly rebuild of 2026-12-26 - BTC-USD null_value (1 tries, 0.1 s)`. ההחלטה האחרונה היא של 12-25 (executed, בלי rebalance, בלי יעדים).
  - equity ‏93,819.73 (-6.18%), regime risk_off, ‏normal. התיק כולו מזומן.
  - ההתראה של הריצה נכנסה לתור בגלל שעות השקט.
- אין כניסות שממתינות, ולכן לא נקראו חדשות ואין veto או shrink.
- backlog 71(g): זה המקרה ה-12, והלילה השלישי ברציפות (12-24, 12-25, 12-26). ריצות 01:07 ו-06:03 ינסו שוב.

### מילוי (01:07 UTC)
- סנכרון: merge-tree יצא 0. `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): עדיין אין החלטה. `[cycle] backlog 71: no hourly rebuild of 2026-12-26 - BTC-USD null_value (1 tries, 0.1 s)`. אין מילויים ואין fill_source. ‏equity ‏93,819.73.
- ריצת הבוקר (06:03) תנסה שוב.

### בוקר (06:03 UTC)
- סנכרון: merge-tree יצא 0.
- `cycle --book crypto` (rc 0): הבנייה מנרות שעתיים הצליחה: `השורה היומית של 2026-12-26 ב-Yahoo ריקה - היום נבנה מ-24 נרות שעתיים של Yahoo (close BTC-USD 49,300.90)`.
  - decided_now true: ההחלטה של 2026-12-26 התקבלה כשש שעות אחרי הזמן. rebalance true, בלי יעדים (risk_off), ולכן התיק נשאר במזומן. ההזמנה pending, ואין מה למלא.
  - equity ‏93,819.73 (-6.18%).
- `summary --book crypto --send`: exit 3, לא נמסר. `[notify] ntfy failed: HTTP 429 code 42908 - limit reached: daily message quota reached` (backlog 88).
  - לפי שלב 3 נשלח ב-PushNotification ב-06:04 UTC (08:04 שעון ישראל, אחרי שעות השקט), עם 'כסף נייר' ו'אין יתרון מוכח' (dsr.json value ‏0.2938).
  - פריט דחוף: `2 skipped runs in 24 h (last: null_value)`.
  - `summary --ack 2026-12-27T01:07:51+00:00`: acked 2.
- דשבורד: dataset גרסה 282, ה-blob הקודם נמחק, ורשימת data/users ריקה.
- `postmortem`: pending 0.

## קבצים ששונו
- `state/*`
- `state/backlog.md` (71(g), המקרה ה-12)
- הלוג הזה

## החלטות
- אין התערבות של Claude: אין כניסות, והתיק במזומן.

## כשלים בדרך
- הבנייה מנרות שעתיים של 12-26 נכשלה בשתי ריצות הלילה (null_value) והצליחה רק בבוקר. זו תקלה ידועה, backlog 71(g).
- סיכום הבוקר לא עבר ב-ntfy בגלל המכסה היומית (backlog 88).

## אימות
- `verify --book crypto` 0 בשתי הריצות. `cycle --book crypto` 0 בשלוש הריצות. `summary` 3 (לא נמסר), ונשלח במקום זה ב-PushNotification.

## עבודה ידנית חוזרת → לאוטומציה
- backlog 71(g): ניסיון חוזר של הבנייה השעתית בתוך הריצה. שלושה לילות ברצף מצדיקים לקדם את זה.

## בזבוז טוקנים
- נמוך.
