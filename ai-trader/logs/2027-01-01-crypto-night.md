# 2027-01-01 - לילה קריפטו (cycle)

## הבקשה
משימות הלילה של תיק הקריפטו (נייר): החלטה ב-00:12 UTC, מילוי ב-01:07, סיכום בוקר ב-06:03.

## מה נעשה
### החלטה (00:12 UTC)
- סנכרון: merge-tree יצא 0 וה-merge עבר.
- `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): decided_now false. השורה היומית של 2026-12-31 חסרה, והבנייה מנרות שעתיים נדחתה: `[cycle] backlog 71: no hourly rebuild of 2026-12-31 - BTC-USD null_value (1 tries, 0.1 s)`.
  - ההחלטה של 12-30 כבר executed בלי יעדים. regime risk_off, התיק במזומן, equity ‏93,819.73 (-6.18%), normal.
  - ההתראה נכנסה לתור בגלל שעות השקט.
- אין כניסות שממתינות, ולכן לא נקראו חדשות ואין veto או shrink.
- backlog 71(g): המקרה ה-15 ב-26 לילות. נוספה שורה.

### מילוי (01:07 UTC)
- סנכרון: merge-tree יצא 0. `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): decided_now true. היום של 12-31 נבנה מ-24 נרות שעתיים (close BTC-USD 49,315.76). החלטה 2026-12-31: risk_off, בלי יעדים. אין מילויים ואין fill_source.
  - אותה ריצה סימנה revised_close: הסגירה שעליה הוחלט 12-30 (מנרות שעתיים) תוקנה ב-‎+37.9bp (סף 5bp, backlog 70). ההחלטה לא משתנה: risk_off, בלי יעדים. נרשם ב-backlog 71(g).
  - equity ‏93,819.73 (-6.18%), normal. ההתראה נכנסה לתור בגלל שעות השקט.

### בוקר (06:03 UTC)
- סנכרון: merge-tree יצא 0.
- `cycle --book crypto` (rc 0): decided_now false. ההחלטה של 12-31 כבר executed בלי יעדים. השורה היומית של 12-31 עדיין ריקה, והיום נבנה שוב מנרות שעתיים באותה סגירה (BTC-USD 49,315.76). equity ‏93,819.73 (-6.18%), risk_off, normal.
- `summary --book crypto --send`: exit 3, לא נמסר (ntfy 429 code 42908, הבוקר השישי ברצף, backlog 88). אין urgent.
  - נשלח ב-PushNotification ב-06:04 UTC, עם 'כסף נייר' ו'אין יתרון מוכח' (dsr ‏0.2938).
  - `summary --ack 2027-01-01T01:08:06+00:00`: acked 2.
- משתני Telegram עדיין לא מוגדרים בקונטיינר (נבדק ב-06:04). מצב שקט: לא שואלים שוב.
- דשבורד: dataset גרסה 319 (blob 0c85731b…), ה-blob הקודם נמחק, ורשימת data/users ריקה.
- `postmortem`: pending 0.

## קבצים ששונו
- `state/crypto/*`, `state/backlog.md` (71(g), שתי שורות)
- הלוג הזה

## החלטות
- אין veto ואין shrink.

## כשלים בדרך
- השורה היומית של 12-31 ב-Yahoo חסרה, והבנייה מנרות שעתיים נדחתה (backlog 71). ריצת 01:07 בנתה את היום מנרות שעתיים והחליטה.
- ntfy 429 (מכסה יומית), הסיכום נשלח ב-PushNotification.

## אימות
- `verify --book crypto` 0 (פעמיים), `cycle --book crypto` 0 (שלוש פעמים), `summary` 3 ואחריו push ו-ack, `postmortem` pending 0.

## עבודה ידנית חוזרת → לאוטומציה
- אין.

## בזבוז טוקנים
- נמוך.
