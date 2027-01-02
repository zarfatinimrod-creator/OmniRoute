# 2026-12-31 - לילה קריפטו (cycle)

## הבקשה
משימות הלילה של תיק הקריפטו (נייר): החלטה ב-00:12 UTC, מילוי ב-01:07, סיכום בוקר ב-06:03.

## מה נעשה
### החלטה (00:12 UTC)
- סנכרון: merge-tree יצא 0 וה-merge עבר.
- `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): decided_now true, החלטה 2026-12-30 בזמן.
  - השורה היומית של 12-30 ב-Yahoo ריקה, והיום נבנה מ-24 נרות שעתיים (close BTC-USD 49,749.52). זה לא נספר כמקרה של backlog 71(g), כי ההחלטה יצאה בריצה הזו.
  - regime risk_off, בלי יעדים. התיק במזומן, equity ‏93,819.73 (-6.18%), normal. executed ריק.
  - ההתראה נכנסה לתור בגלל שעות השקט.
- אין כניסות שממתינות, ולכן לא נקראו חדשות ואין veto או shrink.
- backlog 71(g): נוספה שורה ל-12-30 ("no case").

### מילוי (01:07 UTC)
- סנכרון: merge-tree יצא 0. `verify --book crypto` (exit 0): ALL CHAINS OK.
- `cycle --book crypto` (rc 0): אין מילויים ואין fill_source. ההחלטה של 12-30 עברה ל-executed בלי יעדים (risk_off), כך שאין פקודה למלא.
  - equity ‏93,819.73 (-6.18%), normal. ההתראה נכנסה לתור בגלל שעות השקט.

### בוקר (06:03 UTC)
- סנכרון: merge-tree יצא 0.
- `cycle --book crypto` (rc 0): decided_now false. השורה היומית של 12-30 עדיין ריקה, והיום נבנה שוב מ-24 נרות שעתיים: close BTC-USD 49,947.93, כלומר ‎+39.9bp מול הקריאה שעליה הוחלט (49,749.52). אין event של revised_close, כי הבדיקה מחכה לשורה היומית. ההחלטה לא משתנה: risk_off, בלי יעדים. נרשם ב-backlog 71(g).
  - equity ‏93,819.73 (-6.18%), normal. התיק במזומן.
- `summary --book crypto --send`: exit 3, לא נמסר (ntfy 429 code 42908, הבוקר החמישי ברצף, backlog 88). אין urgent.
  - נשלח ב-PushNotification ב-06:04 UTC, עם 'כסף נייר' ו'אין יתרון מוכח' (dsr ‏0.2938).
  - `summary --ack 2026-12-31T01:08:01+00:00`: acked 2.
- משתני Telegram עדיין לא מוגדרים בקונטיינר (נבדק ב-06:04). מצב שקט: לא שואלים שוב.
- דשבורד: dataset גרסה 310 (blob 55c7189a…), ה-blob הקודם נמחק, ורשימת data/users ריקה.
- `postmortem`: pending 0.

## קבצים ששונו
- `state/crypto/*`, `state/backlog.md` (71(g), שתי שורות)
- הלוג הזה

## החלטות
- אין veto ואין shrink.

## כשלים בדרך
- ntfy 429 (מכסה יומית), הסיכום נשלח ב-PushNotification.

## אימות
- `verify --book crypto` 0 (פעמיים), `cycle --book crypto` 0 (שלוש פעמים), `summary` 3 ואחריו push ו-ack, `postmortem` pending 0.

## עבודה ידנית חוזרת → לאוטומציה
- אין.

## בזבוז טוקנים
- נמוך.
