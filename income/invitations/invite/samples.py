"""Sample orders with obviously fictional details (surnames פלוני / אלמוני, venue 'הדוגמה').

One per template, for template checks; SALES lists the eight used for the sales kit.
"""

HOSTS_WEDDING = ["הורי הכלה: רונית ויוסי פלוני", "הורי החתן: מיכל ודני אלמוני"]

SAMPLES = {
    "classic-gold": {
        "event": "wedding",
        "names": ["נועה", "איתי"],
        "date": "2027-06-17",
        "venue": "גני הדוגמה",
        "address": "רחוב הדוגמה 1, תל אביב",
        "hosts": HOSTS_WEDDING,
    },
    "midnight-botanical": {
        "event": "sheva_brachot",
        "names": ["שירה", "אליעזר"],
        "date": "2027-05-25",
        "schedule": [{"time": "19:30", "label": "סעודת שבע ברכות"}],
        "venue": "בית משפחת פלוני",
        "address": "רחוב הדוגמה 12, ירושלים",
        "hosts": ["המארחים: חנה ומשה פלוני"],
    },
    "blush-arch": {
        "event": "engagement",
        "names": ["מאיה", "עומר"],
        "date": "2027-02-18",
        "venue": "מסעדת הדוגמה",
        "address": "רחוב הדוגמה 5, חיפה",
        "hosts": ["משפחות פלוני ואלמוני"],
    },
    "henna-royal": {
        "event": "henna",
        "names": ["אור", "דניאל"],
        "date": "2027-06-15",
        "venue": "אולם הדוגמה",
        "address": "רחוב הדוגמה 8, אשדוד",
        "hosts": ["משפחות פלוני ואלמוני"],
    },
    "tallit": {
        "event": "bar_mitzvah",
        "names": ["יונתן"],
        "date": "2027-06-21",
        "schedule": [
            {"time": "08:00", "label": "תפילת שחרית ועלייה לתורה", "place": "בבית הכנסת הדוגמה"},
            {"time": "19:30", "label": "קבלת פנים"},
        ],
        "venue": "אולם הדוגמה",
        "address": "רחוב הדוגמה 4, באר שבע",
        "hosts": ["ההורים: רחל ואבי פלוני"],
    },
    "pressed-flowers": {
        "event": "bat_mitzvah",
        "names": ["תמר"],
        "date": "2027-03-04",
        "venue": "גן הדוגמה",
        "address": "רחוב הדוגמה 9, רחובות",
        "hosts": ["ההורים: ענבל ורועי אלמוני"],
    },
    "sky-olive": {
        "event": "brit",
        "date": "2027-01-21",
        "venue": "בית הכנסת הדוגמה",
        "address": "רחוב הדוגמה 3, פתח תקווה",
        "hosts": ["ההורים: הדס ויוסי פלוני", "הסבים והסבתות: משפחות פלוני ואלמוני"],
    },
    "noir-gold": {
        "event": "adult_birthday",
        "names": ["דנה"],
        "age": "40",
        "gender": "f",
        "date": "2027-02-06",
        "schedule": [{"time": "21:00", "label": ""}],
        "venue": "בר הדוגמה",
        "address": "רחוב הדוגמה 20, תל אביב",
        "note": "נא לאשר הגעה עד 30.01",
    },
    "minimal-ink": {
        "event": "wedding",
        "names": ["ליה", "גיא"],
        "date": "2027-06-24",
        "venue": "חוות הדוגמה",
        "address": "דרך הדוגמה, עמק יזרעאל",
        "hosts": HOSTS_WEDDING,
    },
    "henna-sand": {
        "event": "henna",
        "names": ["רוני", "שחר"],
        "date": "2027-07-08",
        "venue": "חצר הדוגמה",
        "address": "רחוב הדוגמה 2, יפו",
    },
    "navy-thirteen": {
        "event": "bar_mitzvah",
        "names": ["אריאל"],
        "date": "2027-11-11",
        "schedule": [{"time": "19:30", "label": "קבלת פנים"}, {"time": "20:30", "label": "ברכות וריקודים"}],
        "venue": "אולם הדוגמה",
        "address": "רחוב הדוגמה 7, נתניה",
        "hosts": ["ההורים: שרון ואייל אלמוני"],
    },
    "sage-minimal": {
        "event": "housewarming",
        "names": ["רוני", "אלון"],
        "date": "2027-04-15",
        "venue": "",
        "address": "רחוב הדוגמה 14, דירה 6, מודיעין",
    },
    "retro-poster": {
        "event": "adult_birthday",
        "names": ["גל"],
        "age": "30",
        "gender": "m",
        "date": "2027-08-19",
        "schedule": [{"time": "21:30", "label": ""}],
        "venue": "גג הדוגמה",
        "address": "רחוב הדוגמה 30, תל אביב",
    },
    "home-line": {
        "event": "housewarming",
        "date": "2027-09-02",
        "venue": "",
        "address": "רחוב הדוגמה 21, כפר סבא",
        "hosts": ["משפחת אלמוני"],
    },
    "grad-night": {
        "event": "graduation",
        "date": "2027-07-01",
        "venue": "גן הדוגמה",
        "address": "רחוב הדוגמה 11, באר שבע",
        "hosts": ["נועם, יעל ותום"],
    },
    "confetti": {
        "event": "kids_birthday",
        "names": ["אורי"],
        "age": "5",
        "gender": "m",
        "date": "2027-03-11",
        "venue": "גינת הדוגמה",
        "address": "רחוב הדוגמה 6, הרצליה",
        "note": "מביאים כובע ובקבוק מים",
    },
    "balloons": {
        "event": "kids_birthday",
        "names": ["נגה"],
        "age": "4",
        "gender": "f",
        "date": "2027-05-07",
        "schedule": [{"time": "10:30", "label": ""}],
        "venue": "פארק הדוגמה",
        "address": "רחוב הדוגמה 15, הוד השרון",
    },
}

for _tid, _o in SAMPLES.items():
    _o["template"] = _tid

# eight images for the sales kit, covering the main event types; the reel uses REEL
SALES = [
    "classic-gold",
    "tallit",
    "pressed-flowers",
    "sky-olive",
    "confetti",
    "henna-royal",
    "noir-gold",
    "blush-arch",
]
REEL = "classic-gold"
# catalog numbering the client sees: the eight sales samples first, then every other design
CATALOG = SALES + sorted(t for t in SAMPLES if t not in SALES)
