"""The owner's step list, in Hebrew, with the English values he pastes. Written by the
build into the output folder (handover-he.md).

This file is public, so it holds no detail of the owner: country, tax form, payout method
and tax notes come at build time from an owner-notes JSON file kept outside the repository
(build.py --owner-notes FILE, or the DESIGNCAT_OWNER_NOTES variable). Every key is optional;
a missing key falls back to the generic line below. Keys: "account", "tax_form", "payout",
"teepublic_payout", "tax_note" (each a Hebrew sentence or two).
"""
import json

from .listings import DARK_GARMENTS, STICKER_MIN_STROKE

GENERIC = {
    "account": "השם באנגלית בדיוק כמו בתעודה, והמדינה שבה אתה גר.",
    "tax_form": "בתוך הפורטל מלא את טופס המס שהפורטל מבקש. בלי הטופס Adobe מעכבת חלק גדול יותר מהתשלום.",
    "payout": "חבר את אמצעי התשלום שהפורטל מציע ושמתאים לך.",
    "teepublic_payout": "את אמצעי התשלום שמתאים לך",
    "tax_note": "מס: בדוק מה נדרש ממך על הכנסה צדדית קבועה. זה לא ייעוץ מס.",
}


def load_notes(path):
    """The owner notes as a dict (empty when no file is given)."""
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("owner notes must be a JSON object")
    unknown = set(data) - set(GENERIC)
    if unknown:
        raise ValueError("unknown owner-note keys: %s" % ", ".join(sorted(unknown)))
    return {k: str(v) for k, v in data.items()}


def handover_text(batches, stock_count, pod_count, set_names, notes=None):
    n = dict(GENERIC)
    n.update(notes or {})
    sets = "\n".join("- %s: %s" % (k, v) for k, v in set_names.items())
    batch_lines = "\n".join(
        "- שבוע %d: הקובץ `adobe-stock/%s` ו-%d קובצי ה-SVG שהוא מונה." % (i + 1, name, k)
        for i, (name, k) in enumerate(batches)
    )
    return f"""# קטלוג עיצובים וקטוריים: מה נשאר לך לעשות

כל הקבצים כבר מוכנים. אתה רק נכנס לחשבונות שלך, מעלה ולוחץ שליחה. אף אחד לא יצר בשבילך חשבון,
לא הקליד סיסמה ולא שילם כלום. אין כאן הוצאה.

## מה יש בתיקייה

- `adobe-stock/`: {stock_count} קובצי SVG (וקטור) ו-4 קובצי CSV עם כותרת, מילות מפתח וקטגוריה לכל קובץ.
- `adobe-stock/previews/`: תמונות תצוגה לבדיקה בלבד. לא מעלים אותן.
- `teepublic/`: {pod_count} קובצי PNG שקופים בגודל 5000x5500 להדפסה על חולצות, וגם `teepublic-listings.md`
  עם הטקסט להדבקה.
- `contact-sheets/`: דף מקבץ לכל סדרה, כדי לראות הכול במבט אחד.

הסדרות ב-Adobe Stock:
{sets}

## Adobe Stock (פעם אחת)

1. היכנס ל-https://contributor.stock.adobe.com עם ה-Adobe ID שלך (חינם). {n["account"]}
2. {n["tax_form"]}
3. {n["payout"]}

## Adobe Stock (כל שבוע, קבוצה אחת של 20)

{batch_lines}

4. גרור את 20 קובצי ה-SVG של אותו שבוע אל Uploaded Files. אחר כך בלשונית New בחר "Upload CSV", בחר את
   קובץ ה-CSV של השבוע ורענן את הדף. הכותרות ומילות המפתח נכנסות לבד.
5. לפני Submit בדוק בכל קובץ:
   - Content type: Vectors
   - סמן את התיבה "Created using generative AI tools" בכל {stock_count} הקבצים.
     הסיבה: העיצובים נוצרו על ידי קוד שכתב Claude (כלי AI) לפי מפרט טקסט.
   - אל תסמן "People and Property are fictional": אין בעיצובים אנשים ולא נכסים.
   - אל תסמן את הקובץ כ-illustrative (שימוש עריכתי בלבד).
   - בלי releases
   ואז לחץ Submit.
6. אם מגיעה דחייה, העבר לי את ההודעה כמו שהיא, בלי לשנות.

## TeePublic

7. פתח בעצמך חשבון אמן ב-TeePublic, ובהגדרות התשלום חבר {n["teepublic_payout"]}.
8. לכל אחד מ-{pod_count} קובצי ה-PNG: העלה את הקובץ, והדבק מתוך `teepublic/teepublic-listings.md` את
   Title, Description, Main tag ו-Tags. בחר את הצבעים והמוצרים המוצעים שכתובים שם. השאר mature content
   כבוי. פרסם.
   - בכל עיצוב: כבה בצבעי הבגד את כל הצבעים הכהים ({DARK_GARMENTS}) והשאר רק בהירים. הקווים
     בעיצובים כהים ונעלמים על בגד כהה.
   - מוצרים: רק מה שכתוב בשורת Suggested products. מדבקה מופיעה שם רק בעיצוב שהקו הדק ביותר בו עבה
     לפחות {STICKER_MIN_STROKE} פיקסלים. סיכות (pins) לא מציעים בכלל: הקווים דקים מדי בגודל כזה.
9. אם TeePublic מבקשים אימות Stripe, תגיד לי לפני שאתה ממלא משהו.

מחירים לא צריך להזין. כל הטקסטים באנגלית כבר כתובים בקבצים.

## כסף: ציפיות אמיתיות

- Adobe משלמת 33% ממחיר הרישיון נטו. בדוגמה שלהם זה כ-0.99 דולר להורדה במנוי קטן, ולפעמים רק 0.33
  דולר. תשלום יוצא רק מעל 25 דולר.
- עם {stock_count} קבצים בלבד: תכנן 0 עד 5 דולר בחודש בהתחלה. התשלום הראשון כנראה רחוק יותר מחצי שנה, אלא אם
  הקטלוג יגדל. זו הערכה, לא הבטחה.
- TeePublic: לפי מקורות לא רשמיים בערך 4 דולר לחולצה במחיר מלא ו-2 דולר במבצע. עם 20 עיצובים ובלי
  קהל: תכנן 0 עד 3 מכירות בשלושת החודשים הראשונים (0 עד 12 דולר).
- סיכונים: דחיות בגלל דמיון או פשטות, מגבלה שבועית על העלאות, שינויים בתמלוגים, ועמלות המרת מטבע.
- {n["tax_note"]}
"""
