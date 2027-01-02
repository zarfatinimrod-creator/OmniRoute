# 2027-01-02 - לילה קריפטו (cycle)

## הבקשה
משימות הלילה של תיק הקריפטו (נייר): החלטה ב-00:12 UTC, מילוי ב-01:07, סיכום בוקר ב-06:03.

## מה נעשה
### החלטה (00:12 UTC)
- סנכרון: merge-tree יצא 0 וה-merge עבר.
- `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): decided_now false. השורה היומית של 2027-01-01 חסרה, והבנייה מנרות שעתיים נדחתה: `[cycle] backlog 71: no hourly rebuild of 2027-01-01 - BTC-USD null_value (1 tries, 0.1 s)`.
  - ההחלטה של 12-31 כבר executed בלי יעדים. regime risk_off, התיק במזומן, equity ‏93,819.73 (-6.18%), normal.
  - ההתראה נכנסה לתור בגלל שעות השקט.
- אין כניסות שממתינות, ולכן לא נקראו חדשות ואין veto או shrink.
- backlog 71(g): המקרה ה-16 ב-27 לילות, הלילה השני ברצף. נוספה שורה.

### מילוי (01:07 UTC)
- סנכרון: merge-tree יצא 0. `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): אין מילויים ואין fill_source. אין הזמנה ממתינה, כי ההחלטה של 12-31 כבר executed בלי יעדים.
  - הבנייה של 2027-01-01 נדחתה שוב (null_value). equity ‏93,819.73, ‏risk_off. ריצת הבוקר (06:03) תנסה שוב.

### בוקר (06:03 UTC)
- סנכרון: merge-tree יצא 0 וה-merge עבר.
- `cycle --book crypto` (rc 0): decided_now true. היום של 2027-01-01 נבנה מ-24 נרות שעתיים של Yahoo (close BTC-USD ‏47,322.06) והוחלט.
  - ההחלטה של 2027-01-01: pending, rebalance false, בלי יעדים. regime risk_off, התיק במזומן, equity ‏93,819.73 (-6.18%).
- `summary --book crypto --send` יצא 2: נשלח ב-ntfy, עם פריט דחוף אחד: `2 skipped runs in 24 h (last: null_value)` (ריצות 00:12 ו-01:07 שנדחו, backlog 71). newest ‏2027-01-02T01:08:05+00:00.
  - ntfy קיבל את הסיכום הבוקר, אחרי שישה בקרים ברצף של 429 (27/12 עד 1/1). לכן לא נשלח PushNotification.
- `postmortem`: pending 0.
- לוח הבקרה רוענן: dataset גרסה 328, blob ‏2992c493c7ae89ca6386b17ac799dbd8, ה-blob הישן נמחק.

## קבצים ששונו
- `state/crypto/*`, `reports/crypto/2027-01-02.md`, `state/backlog.md` (71(g))
- הלוג הזה

## החלטות
- אין veto ואין shrink.

## כשלים בדרך
- השורה היומית של 2027-01-01 ב-Yahoo חסרה, והבנייה מנרות שעתיים נדחתה (backlog 71). ריצת 01:07 נדחתה באותה דרך. ריצת 06:03 בנתה את היום והחליטה.

## אימות
- `verify --book crypto` 0 (00:12, 01:07), `cycle --book crypto` 0 בשלוש הריצות, `summary` 2 (נשלח, פריט דחוף אחד).

## עבודה ידנית חוזרת → לאוטומציה
- אין.

## בזבוז טוקנים
- נמוך.
