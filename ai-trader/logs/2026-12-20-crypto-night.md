סשן: cycle - ליל קריפטו 2026-12-20 (ספר הקריפטו, כסף נייר, אין יתרון מוכח)

## הבקשה
משימת ההחלטה של הלילה, נורתה 00:12:16 UTC.

## מה נעשה
- סנכרון: merge-tree יצא 0, Already up to date.
- `verify --book crypto`: ALL CHAINS OK (exit 0). ממתינים 9 הפסדים של ספר המניות (-$1,164.16) מ-12-14 (backlog 94). REPEATED CAUSES: dividend_unadjusted_peak, כבר בראש ה-backlog.
- `cycle --book crypto` (rc=0): **אין החלטה ל-2026-12-19.**
  - נר 23:00 UTC ב-Yahoo ריק (null_value, ניסיון 1).
  - זה המקרה השביעי ב-14 לילות, והלילה השני ברצף. נרשם ב-backlog 71 (g).
- ההחלטה של 12-18 (מזומן) כבר executed. הספר במזומן, במצב risk_off, מחיר BTC 46,872.62.
- equity ‏93,819.73 (-6.18%), זהה לתיק הצל.
- `xcheck-tally`: rows 21, flags 6, caught 6, false_alarm 0, miss 0, clean 11, unaudited 3, awaiting 1 (12-18).
- אין כניסות ממתינות, ולכן לא קראתי כותרות.
- התראה אחת נכנסה לתור של שעות השקט.

## קבצים ששונו
- `state/crypto/*`
- `state/backlog.md` (71 g)
- הלוג הזה

## החלטות
- אין התערבות של Claude.

## כשלים בדרך
- נר השעה האחרון ב-Yahoo ריק, ולכן ההחלטה נדחתה. אין חשיפה.

## אימות
- `verify` 0, `cycle` 0.

## עבודה ידנית חוזרת → לאוטומציה
- backlog 71 (g): מקור שני לנר האחרון של היום (נר יומי של Coinbase), דרך חוק 4. שבעה מקרים ב-14 לילות.

## בזבוז טוקנים
- נמוך.

## מילוי (משימת המילוי, נורתה 01:07:26 UTC)
- סנכרון: merge-tree יצא 0, Already up to date. `verify --book crypto`: ALL CHAINS OK.
- `cycle --book crypto` (rc=0): **עדיין אין החלטה ל-2026-12-19.** נר 23:00 ב-Yahoo עדיין ריק (null_value, ניסיון 1).
  - אין הזמנה ממתינה: ההחלטה של 12-18 כבר executed, עם יעדים ריקים. אין מה למלא ואין fill_source.
  - הספר במזומן, risk_off (BTC 46,872.62 מול SMA קרוב ל-69,000), ולכן אין חשיפה בזמן ההמתנה. משימת הבוקר תנסה שוב.
- `xcheck-tally`: rows 21, flags 6, caught 6, false_alarm 0, miss 0, awaiting 1 (12-18).
- equity ‏93,819.73 (-6.18%), זהה לתיק הצל.
- התראה אחת נכנסה לתור של שעות השקט.

## בוקר (משימת סיכום הבוקר, נורתה 06:03:34 UTC)
- סנכרון: merge-tree יצא 0, Already up to date.
- `cycle --book crypto` (rc=0): **ההחלטה ל-2026-12-19 התקבלה בריצה הזו, ב-06:03:49 UTC.**
  - השורה היומית של 12-19 ב-Yahoo ריקה, ולכן היום נבנה מ-24 נרות שעתיים של Yahoo: close BTC-USD 47,045.29. מול Coinbase ‎-0.0bp, בדיקת 5 דקות ‎+0.0bp, would_decline ריק.
  - regime risk_off, ולכן ההחלטה במזומן ובלי יעדים. אין מה למלא.
- `summary --book crypto --send`: **יציאה 3, לא נמסר.** ntfy החזיר HTTP 429 code 42908, כי המכסה היומית נגמרה (backlog 88).
  - הטקסט נשלח ב-PushNotification עם "כסף נייר" ו"אין יתרון מוכח" (DSR 0.2938 ב-`state/crypto/dsr.json`). השעה הייתה 08:04 בישראל, אחרי שעות השקט.
  - ack ל-newest 2026-12-20T01:07:35+00:00 (acked 2).
  - URGENT: "2 skipped runs in 24 h (last: null_value)". אלה ריצות ההחלטה והמילוי של הלילה (backlog 71 g).
- `xcheck-tally`: rows 22, flags 6, caught 6, false_alarm 0, miss 0, clean 12, unaudited 3, awaiting 1 (12-19).
- דשבורד: blob חדש 9975887492c53a5282ca17fec03f4867, ‏datasets/snapshot גרסה 235. ה-blob הישן bb4db9b1 נמחק. data/users/me ריק.
- `postmortem`: אין הפסדי קריפטו. ממתינים 9 ההפסדים של ספר המניות מ-12-14 (backlog 94).
- equity ‏93,819.73 (-6.18%), זהה לתיק הצל.
- הלילה נסגר.
