import os, random, re, hmac, hashlib, datetime as dt
import requests
from flask import Flask, request, send_from_directory, abort

# Ye values hosting ki "Environment Variables" mein dalein, code mein nahi
TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("PHONE_NUMBER_ID", "")
VERIFY = os.environ.get("VERIFY_TOKEN", "")
SECRET = os.environ.get("APP_SECRET", "")
VERSION = os.environ.get("GRAPH_VERSION", "")
BASE = os.environ.get("BASE_URL", "").rstrip("/")

OWNER = os.environ.get("OWNER_NUMBER", "923273002244")
PHONE = "0327-3002244"
BANK = "UBL Bank\nAccount Name: Zinger Plus\nAccount: 0109340032675"

def sml(s, m, l): return {"S": s, "M": m, "L": l}
def ml(m, l): return {"M": m, "L": l}

MENU = {}
def add(title, items):
    for name, price in items:
        MENU[len(MENU) + 1] = (title, name, price if isinstance(price, dict) else {"": price})

add("PIZZA", [(n + " Pizza", sml(600, 1100, 1400)) for n in ("Tikka", "Fajita", "Supreme")] + [
    ("Smoky Pizza", ml(1450, 1800)), ("Stuff Crust", ml(1450, 1950)), ("Bihari Kabab", ml(1450, 1950)),
    ("Pepperoni", ml(1550, 1950)), ("Peri Peri", ml(1450, 2050)), ("Creamy Pizza", sml(700, 1400, 1800)),
    ("Cheese Lover", ml(1200, 1600))] + [(n, ml(1400, 1800)) for n in
    ("Crown Crust", "Italian Thin", "Deep Pan Pizza", "Cheesy Pizza")])
add("BURGERS", [("Patty Burger", 290), ("Chapli Burger", 290), ("Zinger Burger", 390), ("Crunch Burger", 390),
    ("Cheese Zinger", 450), ("Grill Burger", 550), ("Double Decker", 700)])
add("BROAST (H=Half, F=Full)", [("Injected Broast", {"H": 1150, "F": 2250})])
add("FRIES", [("Plain Fries", {"S": 250, "L": 450}), ("Masala Fries", 350), ("Garlic Fries", 500),
    ("BBQ Fries", 550), ("Pizza Fries", 790)])
add("OVEN BAKED WINGS", [("Juicy Wings", 600)] + [(n, 650) for n in
    ("Baked Tangy Wings", "Creamy Wings", "BBQ Wings", "Honey Mustard Wings")])
add("FRIED WINGS", [("Hot Wings", 550), ("Buffalo Wings", 650), ("Thai Sweet Wings", 650), ("Fried Tangy Wings", 650)])
add("WRAPS", [("Fajita Wrap", 600), ("Arabic Wrap", 600), ("Mexican Wrap", 600), ("Grill Wrap", 700)])
add("SHAWARMA", [("Chicken Shawarma", 220), ("Zinger Shawarma", 320), ("Chicken Paratha Shawarma", 300),
    ("Zinger Paratha Shawarma", 350)])
add("PASTA", [(n, {"S": 500, "L": 800}) for n in ("Crunchy Pasta", "Cheesy Pasta")])
add("STICKS", [(n, sml(700, 1450, 1950)) for n in ("Special Stick", "Kabab Stick", "Cheese Stick")])
add("PARATHA / ROLL / PLATTER", [("Pizza Paratha", 600), ("Chicken Cheese Qeema Paratha", 600),
    ("Special Paratha", 650), ("Spin Roll", 650), ("Platter", 1050), ("Calzone Chunks", 1050)])
add("SIDES", [("Hot Shots 10pc", 400), ("Nuggets 5pc", 350), ("Nuggets 10pc", 630)])
add("DIPS", [(n + " Dip", 80) for n in ("Spicy", "BBQ", "Buffalo", "Garlic", "Tangy", "Honey Mustard")])
add("DRINKS", [("Tin Pack 250ml", 120), ("Drink 500ml", 120), ("Drink 1 Liter", 170), ("Drink 1.5 Liter", 220),
    ("Water 500ml", 60), ("Water 1.5L", 100)])

def code_list():
    out, last = [], None
    for n, (title, name, prices) in MENU.items():
        if title != last:
            out.append("\n*%s*" % title)
            last = title
        p = " / ".join(("%s %d" % (k, v)).strip() for k, v in prices.items())
        out.append("%d. %s - %s" % (n, name, p))
    return "\n".join(out).strip()

HELP = ("Apna order aam tareeqe se likhein, misal:\n*1 medium fajita pizza, 2 zinger burger*\n"
        "Order poora ho to *done*, khatam karne ke liye *cancel*.")

NUMS = {"ek": 1, "aik": 1, "one": 1, "two": 2, "teen": 3, "three": 3, "char": 4, "four": 4, "panch": 5, "paanch": 5}
SIZES = {"s": "S", "small": "S", "chota": "S", "choti": "S", "m": "M", "medium": "M", "l": "L", "large": "L",
         "bara": "L", "bari": "L", "h": "H", "half": "H", "f": "F", "full": "F"}
SKIP = set("x chahiye chaye chahie mujhe mujhy mjy bhej bhejo do dy de dein den dena wala wali waly please plz pls "
           "ka ki ke order karna kar i want size g ji main mein mai aa kar kr ake le lunga lon lun ga jaunga jaonga tayyar tyar ready karo karen kren kardo ap aap hum sir bhai yar yaar hai hain takeaway take away pickup home delivery khud".split())
DONE = {"done", "bas", "no", "nahi", "nhi", "ho gaya", "ho gya", "bus"}
YES = {"yes", "y", "haan", "han", "ha", "ji", "g", "ok", "okay", "theek", "confirm"}

def words(text):
    t = text.lower()
    t = re.sub(r"(\d)\s*(ml|pc)\b", r"\1\2", t)
    t = re.sub(r"(\d)\s*(?:litre|liter|ltr|l)\b(?=.*(?:pepsi|coke|cola|sprite|fanta|7up|drink|water|pani))", r"\1 liter ", t)
    t = re.sub(r"(pepsi|coke|cola|sprite|fanta|7up|dew|drink|water|pani)(.*?)(\d(?:\.5)?)\s*(?:litre|ltr|l)\b", r"\1\2\3 liter", t)
    t = re.sub(r"pepsi|coca cola|coke|sprite|fanta|7up|mirinda", "drink", t).replace("pani", "water")
    t = re.sub(r"sauce|sause|souce|chutney|\bsos\b", "dip", t)
    t = re.sub(r"(\d)\.5 liter", r"\1p5 liter", t).replace("500ml drink", "drink 500ml")
    t = re.sub(r"\b(1p5|1)\s*liter", r"\1liter", t)
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", t)]

GROUPS = {"PIZZA": "pizza", "BURGERS": "burger", "BROAST (H=Half, F=Full)": "broast", "FRIES": "frie",
          "OVEN BAKED WINGS": "wing", "FRIED WINGS": "wing", "WRAPS": "wrap", "SHAWARMA": "shawarma",
          "PASTA": "pasta", "STICKS": "stick", "PARATHA / ROLL / PLATTER": "other", "SIDES": "side", "DRINKS": "drink", "DIPS": "dip"}
PICS = {"pizza": "pizzas.jpg", "burger": "cat-burgers.jpg", "broast": "cat-broast.jpg", "frie": "cat-fries.jpg",
        "wing": "cat-wings.jpg", "wrap": "cat-wraps.jpg", "shawarma": "cat-shawarma.jpg", "pasta": "cat-pasta.jpg",
        "stick": "cat-sticks.jpg", "other": "cat-other.jpg", "side": "cat-sides.jpg", "drink": "cat-drinks.jpg", "dip": "cat-dips.jpg"}

def keys(v):
    w = set(words(v[1]))
    if "water" not in w:
        w.add(GROUPS[v[0]])
    return w

NAMES = {n: keys(v) for n, v in MENU.items()}

BRANDS = r"pepsi|coca cola|coke|sprite|fanta|7up|mirinda"
MENU_RE = r"\b(menu|menue|manu|minu|meneu)\b|مینیو|مینو|मेन्यू|मेनू"
NOUN = {"frie": "fries", "wing": "wings", "stick": "stick", "other": "item", "side": "item", "dip": "sauce"}

def brand_of(text):
    m = re.search(BRANDS, text.lower())
    return m[0].title() if m else ""

def resolve(part):
    """Ek cheez -> [tadaad, size, mumkin items]"""
    m = re.fullmatch(r"\s*(\d+)\s*([smlhf]?)\s*(?:[x*]\s*(\d+))?\s*", part, re.I)
    if m:
        n = int(m[1])
        return [int(m[3]) if m[3] else None, m[2].upper(), [n] if n in MENU else []]
    qty, size, name = None, "", []
    for i, w in enumerate(words(part)):
        x = re.fullmatch(r"x?(\d{1,2})x?", w)
        if x and qty is None:
            qty = int(x[1])
        elif (w in NUMS or (w == "do" and i == 0)) and qty is None:
            qty = NUMS.get(w, 2)
        elif w in SIZES:
            size = SIZES[w]
        elif w not in SKIP:
            name.append(w)
    w = set(name)
    found = [n for n in MENU if w and w <= NAMES[n]]
    if len(w) == 1 and w <= set(GROUPS.values()):
        return [qty, size, [n for n in MENU if GROUPS[MENU[n][0]] in w and "water" not in words(MENU[n][1])]]
    exact = [n for n in found if NAMES[n] in (w, w | {"pizza"})]
    if len(exact) == 1 and "pizza" in NAMES[exact[0]] - w:
        exact = exact if len(found) == 1 else []
    res = exact if len(exact) == 1 else found
    if len(res) > 1 and "water" not in w:
        res = [n for n in res if "water" not in NAMES[n]]
    return [qty, size, res]

def split(text):
    return [p for p in re.split(r"[,\n+]+|\b(?:aur|or|and)\b", text, flags=re.I) if p.strip()]

def work(s):
    """Queue ki cheezein cart mein dalein; jahan kami ho wahan sawal lautayein"""
    while s["queue"]:
        qty, size, found = s["queue"][0][:3]
        brand = (s["queue"][0] + [""])[3]
        if qty is not None and not 1 <= qty <= 50:
            s["queue"].pop(0)
            return "How many, Sir? (1 - 50)"
        if len(found) > 1:
            groups = {GROUPS[MENU[n][0]] for n in found}
            if len(groups) == 1:
                g = groups.pop()
                if g == "drink":
                    return "Which drink, Sir? Tin 250ml, 500ml, 1 Liter ya 1.5 Liter?"
                return "Which %s, Sir?" % NOUN.get(g, g)
            return "Which one, Sir?\n" + "\n".join(MENU[n][1] for n in found)
        _, name, prices = MENU[found[0]]
        if list(prices) == [""]:
            size = ""
        elif size not in prices:
            names = {"S": "Small", "M": "Medium", "L": "Large", "H": "Half", "F": "Full"}
            return "Which size, Sir? (%s)\n" % name + " / ".join("%s %d" % (names[k], v) for k, v in prices.items())
        if qty is None:
            s["queue"][0][1] = size
            return "How many, Sir? (%s)" % (name + (" " + size if size else ""))
        if brand and GROUPS[MENU[found[0]][0]] == "drink":
            name += " - " + brand
        s["cart"].append((name + (" (%s)" % size if size else ""), prices[size], qty))
        s["queue"].pop(0)
    return None

def order(s, text):
    q = s.setdefault("queue", [])
    if q:
        qty, size, found = q[0][:3]
        w = words(text)
        num = next((int(x) if x.isdigit() else NUMS.get(x, 2) for x in w
                    if x.isdigit() or x in NUMS or x == "do"), None)
        z = next((SIZES[x] for x in w if x in SIZES), "")
        t = text.strip()
        x = [v for v in resolve(t)[2] if v in found]
        if len(x) > 1 and "water" not in w:
            x = [v for v in x if "water" not in NAMES[v]]
        if len(found) == 1 and num and not z and qty is None and len(w) <= 3 and (size or "" in MENU[found[0]][2]):
            q[0][0] = num
        elif len(found) > 1 and t.isdigit() and int(t) in found:
            q[0][:3] = [qty, size, [int(t)]]
        elif len(found) > 1 and len(x) == 1:
            q[0][:3] = [qty, z or size, x]
        elif len(found) == 1 and z and len(w) <= 2:
            q[0][:3] = [num or qty, z, found]
        else:
            q.clear()
    fresh = not q
    if not q:
        for part in split(text):
            if part.strip().isdigit():
                continue
            item = resolve(part)
            if item[2]:
                q.append(item + [brand_of(part)])
    nothing = fresh and not q
    ask = work(s)
    if ask:
        return ask
    if s["cart"] and not nothing:
        return bill(s["cart"]) + "\n\nAur kuch, Sir? Nahi to *done* likhein."
    return "Ji Sir, kya order karna chahenge? Pizza, burger, shawarma, pasta ya drink?"

def bill(cart):
    lines = ["%d x %s = %d" % (q, n, p * q) for n, p, q in cart]
    total = sum(p * q for _, p, q in cart)
    return "\n".join(lines) + "\nDelivery: Free\n*Total: Rs %d*" % total

TIME_RE = r"delivery time|kitn[ie] (der|dair|time|tym|minute)|kab (tak|aa|mil)|how long|time (lag|kitna)"
TAKE_RE = r"take ?away|pick ?up|\baa ?(k|ke|kar|kr) (le|li|receive)|khud (le|aa|utha)|\ble (jaun|jaon|lun|lon)|receive kar"
DELIV_RE = r"deliver|ghar|home|bhej"
ACC_RE = r"account|acount|\bubl\b|bank|online|transfer"
OK_RE = r"\b(done|ok|okay|yes|haan|han|ji|confirm|theek|thek|thik|bas|sahi)\b"
DONE_RE = r"\b(done|bas|confirm|ok|okay|no|nahi|nhi|ho ?ga?ya)\b"
T_DEL = "Delivery max 35 minute mein ho jayegi, Sir."
T_TAKE = "Order 15-20 minute mein ready hoga, aa kar le jayein, Sir."

def ask_details(s):
    s["step"] = "details"
    if s["mode"] == "Takeaway":
        return T_TAKE + "\nApna naam aur phone number likhein."
    return T_DEL + "\nApna naam, poora pata aur phone number likhein."

CANCEL_RE = r"\b(cancel|remove|delete|hata ?do|hata ?dein|hata|nikal ?do|nikal|khatam|nahi chahiye|nai chahiye|mat karo|na karo)\b"
FIX_RE = r"\b(nahi|nai|nhi|no|sorry|ghalat|galat|galti|change|badal)\b"

def base(name):
    return name.split(" (")[0].split(" - ")[0]

def choice(low, options):
    """Aakhri baat wali pasand; "online nahi, cash" mein cash"""
    hits = []
    for value, rx in options:
        for m in re.finditer(rx, low):
            refused = re.match(r"\W*(nahi|nai|nhi|mat)\b(?!\W*(nahi|nai))", low[m.end():])
            hits.append((not refused, m.start(), value))
    good = [h for h in hits if h[0]]
    return max(good)[2] if good else None

def pick_pay(low):
    return choice(low, (("Cash", r"\b(cash|cod)\b"), ("UBL online transfer", r"\b(online|ubl|bank|transfer)\b")))

def pick_mode(low):
    return choice(low, (("Takeaway", r"take ?away|pick ?up|aa ?(k|ke|kar|kr) (le|li|receive)|khud (le|aa)"), ("Home delivery", r"home|delivery|deliver|ghar")))

def targets(clause):
    clean = re.sub(r"\b(wala|wali|wale|order|karo|kar|do|dein|please|plz|pehle|pehla|purana|purani|last|wo|woh|sab|sara|mera|meri|ko|ki|ka|ab|sir)\b", " ", re.sub(CANCEL_RE, " ", clause))
    ids = []
    for p in split(clean):
        if not p.strip().isdigit():
            ids += resolve(p)[2]
    return {MENU[n][1] for n in ids}, clean.strip()

def edit_cart(s, low):
    """Cheez hatana ya badalna. (badla?, jo naya order karna hai)"""
    cart = s["cart"]
    old, new = "", ""
    m = re.search(r"(.*?)\b(?:ki|ke) (?:jagah|bajaye)\b(.*)", low)
    c = re.search(CANCEL_RE, low)
    if m:
        old, new = m[1], m[2]
    elif c:
        old, new = low[:c.start()], low[c.end():]
        if not targets(old)[0] and not re.search(r"\b(last|purana|purani|pehle|wo|woh)\b", old):
            old, new = new, ""
    else:
        return False, low
    names, _ = targets(old)
    s.pop("queue", None)
    if names:
        cart[:] = [x for x in cart if base(x[0]) not in names]
    elif cart and re.search(r"\b(last|purana|purani|pehle|wo|woh)\b", low):
        cart.pop()
    else:
        return False, low
    return True, targets(new)[1]

def fix_last(s, low):
    """"nahi, large kar do" ya "nahi, 3 zinger burger" -> purani cheez badlein"""
    cart = s["cart"]
    if not cart or s.get("queue") or not re.search(FIX_RE, low):
        return False, low
    clean = re.sub(FIX_RE, " ", re.sub(r"\b(wala|wali|wale|order|karo|kar|do|dein|please|plz|pehle|pehla|purana|purani|last|wo|woh|sab|sara|mera|meri|ko|ki|ka|ab|sir)\b", " ", low)).strip(" ,.")
    found = [resolve(p) for p in split(clean)]
    found = [f for f in found if f[2]]
    if found:
        for qty, size, ids in found:
            names = {MENU[n][1] for n in ids}
            groups = {GROUPS[MENU[n][0]] for n in ids}
            same = [x for x in cart if base(x[0]) in names]
            last = cart[-1]
            if not same and any(MENU[n][1] == base(last[0]) and GROUPS[MENU[n][0]] in groups for n in MENU):
                same = [last]
            for x in same:
                cart.remove(x)
        return True, clean
    z = next((SIZES[w] for w in words(clean) if w in SIZES), "")
    num = re.search(r"\b(\d{1,2})\b", clean)
    if not (z or num):
        return False, low
    name, price, qty = cart[-1]
    prices = next(v[2] for v in MENU.values() if v[1] == base(name))
    if z in prices:
        name, price = base(name) + " (%s)" % z, prices[z]
    cart[-1] = (name, price, int(num[1]) if num and 0 < int(num[1]) <= 50 else qty)
    return True, ""

def summary(s):
    acc = "\n\n" + BANK + "\n(Transfer karke screenshot bhej dein.)" if s["pay"] != "Cash" else ""
    return (bill(s["cart"]) + "\n\n" + s["mode"] + ": " + s["details"] + "\nPayment: " + s["pay"] + acc +
            "\n\nConfirm karne ke liye *ok* likhein.")

def is_open(now=None):
    now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=5)))
    return now.hour >= 10 or now.hour < 4

# ---------- WhatsApp ----------
def send(to, kind, body):
    try:
        r = requests.post("https://graph.facebook.com/%s/%s/messages" % (VERSION, PHONE_ID),
            headers={"Authorization": "Bearer " + TOKEN},
            json={"messaging_product": "whatsapp", "to": to, "type": kind, kind: body}, timeout=20)
        if not r.ok:
            print("SEND ERROR", r.status_code, r.text)
            return None
        return r.json()["messages"][0]["id"]
    except Exception as e:
        print("SEND ERROR", e)
        return None

def say(to, text):
    return send(to, "text", {"body": text})

def send_menu(to):
    send(to, "video", {"link": BASE + "/media/zinger-plus-menu.mp4"})
    for f in ("menu1.jpg", "menu2.jpg"):
        send(to, "image", {"link": BASE + "/media/" + f})

# ---------- Baat cheet ----------
users, seen, owner_msgs = {}, set(), {}

def handle(user, msg):
    text = msg.get("text", {}).get("body", "").strip()
    low = text.lower()
    if user == OWNER:
        say(user, "Theek hai, naye orders yahan aayenge.")
        return
    s = users.get(user)
    if msg["type"] == "image" and (not s or s["step"] == "shot"):
        send(OWNER, "image", {"id": msg["image"]["id"], "caption": "Payment screenshot: +" + user +
                              "\nBank app mein raqam zaroor check karein."})
        users.pop(user, None)
        say(user, "Screenshot mil gaya. Restaurant payment check karke order confirm karega. Shukriya!")
        return
    if not is_open():
        say(user, "ZINGER Plus subah 10 baje se raat 4 baje tak khula hota hai. Us waqt order karein.")
        return
    if s and s.get("cart") is not None and s["step"] in ("order", "mode", "details", "pay", "confirm"):
        changed, rest = edit_cart(s, low)
        if not changed:
            changed, rest = fix_last(s, low) if s["step"] != "details" else (False, low)
        if changed:
            say(user, "Ok Sir, theek kar diya.")
            if rest:
                reply = order(s, rest)
                if s["queue"]:
                    s["step"] = "order"
                    say(user, reply)
                    return
            if not s["cart"]:
                s["step"] = "order"
                say(user, "Ab kya order karna chahenge, Sir?")
            elif s["step"] == "confirm":
                say(user, summary(s))
            else:
                say(user, bill(s["cart"]))
            return
    if re.search(r"\bcancel\b", low):
        users.pop(user, None)
        say(user, "Order cancel ho gaya. Dobara order ke liye *menu* likhein.")
        return
    if s and s["step"] in ("pay", "confirm") and re.search(r"(address|pata|naam|number).*(change|ghalat|galat|badal|sahi)|(change|ghalat|galat|badal).*(address|pata|naam|number)", low):
        s["step"] = "details"
        say(user, "Ok Sir, naam, poora pata aur phone number dobara likhein.")
        return
    if s and s["step"] in ("order", "details", "confirm"):
        pay = pick_pay(low)
        mode = pick_mode(low) if s["step"] != "details" else None
        if s["step"] == "confirm" and (pay or mode):
            s["pay"], s["mode"] = pay or s["pay"], mode or s["mode"]
            say(user, "Ok Sir.")
            say(user, summary(s))
            return
        if pay:
            s["pay"] = pay
        if mode:
            s["mode"] = mode
    step = s["step"] if s else ""
    info = []
    if re.search(TIME_RE, low):
        info.append(T_DEL + " Takeaway 15-20 minute mein ready.")
    if step not in ("pay", "details") and re.search(ACC_RE, low):
        info.append("UBL online transfer:\n" + BANK)
    take = step != "details" and bool(re.search(TAKE_RE, low))
    for line in info:
        say(user, line)
    items = any(resolve(p)[2] for p in split(text))
    if (info or take) and not items:
        if take:
            s = s or users.setdefault(user, {"step": "order", "cart": []})
            s["mode"] = "Takeaway"
            say(user, ask_details(s) if s["cart"] and not s.get("queue") else T_TAKE + " Kya tayyar karein?")
        return
    menu = bool(re.search(MENU_RE, low))
    found = any(resolve(p)[2] for p in split(text))
    if (not s or s["step"] == "shot") and not menu and not found:
        users[user] = {"step": "greet", "cart": []}
        say(user, "Assalam o Alaikum Sir! ZINGER Plus mein khush aamdeed. Aap kaise hain? 😊")
        return
    if s and s["step"] in ("greet", "wait") and not menu and not found:
        if s["step"] == "greet":
            sick = re.search(r"bimar|beemar|theek na|thek na|tabiyat (kharab|theek nahi)", low)
            say(user, "Allah aap ko sehat de." if sick else random.choice(["Alhamdulillah! 😊"] * 3 + ["Masha Allah! 😊"]))
            s["step"] = "wait"
        else:
            say(user, "Ji Sir, batayein?")
        return
    if not s or s["step"] in ("greet", "wait", "shot") or menu:
        if s and s["step"] not in ("greet", "wait", "shot"):
            s["step"] = "order"
            s.pop("queue", None)
        else:
            s = users[user] = {"step": "order", "cart": []}
        send_menu(user)
        if not found:
            if take:
                s["mode"] = "Takeaway"
            return
    if take:
        s["mode"] = "Takeaway"
    step = s["step"]
    if step == "order":
        if s["cart"] and not s.get("queue") and not items and re.search(DONE_RE, low):
            if s.get("mode"):
                say(user, ask_details(s))
            else:
                s["step"] = "mode"
                say(user, "Home delivery ya takeaway, Sir?")
        elif text:
            reply = order(s, text)
            found = s["queue"][0][2] if s["queue"] else []
            shown, sent = s.setdefault("shown", []), set()
            for ids in [resolve(p)[2] for p in split(text) if not p.strip().isdigit()] + [found]:
                groups = {GROUPS[MENU[n][0]] for n in ids}
                if len(groups) == 1:
                    g = groups.pop()
                    if g not in sent and (g not in shown or len(found) > 1 and set(ids) == set(found)):
                        sent.add(g)
                        send(user, "image", {"link": BASE + "/media/" + PICS[g]})
                        shown.append(g)
            say(user, reply)
    elif not text:
        say(user, "Ji Sir, likh kar batayein.")
    elif step == "mode":
        if take or re.search(r"\btake\b|aa", low):
            s["mode"] = "Takeaway"
        elif re.search(DELIV_RE, low):
            s["mode"] = "Home delivery"
        else:
            say(user, "Home delivery ya takeaway, Sir?")
            return
        say(user, ask_details(s))
    elif step == "details":
        s["details"] = text
        if s.get("pay"):
            s["step"] = "confirm"
            say(user, summary(s))
        else:
            s["step"] = "pay"
            say(user, "Payment kaise karenge, Sir? Cash ya UBL online transfer?")
    elif step == "pay":
        pay = pick_pay(low)
        if not pay:
            say(user, "Cash ya UBL online, Sir?")
            return
        s["pay"], s["step"] = pay, "confirm"
        say(user, summary(s))
    elif step == "confirm":
        if not re.search(OK_RE, low) or re.search(r"\b(nahi|nhi|no)\b", low):
            say(user, "Confirm ke liye *ok*, warna *cancel* likhein.")
            return
        mid = say(OWNER, "*NAYA ORDER* (%s)\n%s\n\n%s\nWhatsApp: +%s\nPayment: %s"
                  % (s["mode"], bill(s["cart"]), s["details"], user, s["pay"]))
        if not mid:
            say(user, "Order restaurant tak nahi pohancha. Meharbani karke call karein: " + PHONE)
            return
        owner_msgs[mid] = user
        say(user, "✅ *Aap ka order confirm ho gaya hai, Sir!*\n" + (T_TAKE if s["mode"] == "Takeaway" else T_DEL))
        users.pop(user)

# ---------- Web server ----------
app = Flask(__name__)

@app.get("/media/<name>")
def media(name):
    if name not in ("menu1.jpg", "menu2.jpg", "zinger-plus-menu.mp4", *PICS.values()):
        abort(404)
    return send_from_directory(app.root_path, name)

@app.get("/webhook")
def verify():
    a = request.args
    if VERIFY and a.get("hub.verify_token") == VERIFY:
        return a.get("hub.challenge", "")
    abort(403)

@app.post("/webhook")
def webhook():
    sig = "sha256=" + hmac.new(SECRET.encode(), request.get_data(), hashlib.sha256).hexdigest()
    if not SECRET or not hmac.compare_digest(sig, request.headers.get("X-Hub-Signature-256", "")):
        abort(403)
    for entry in request.get_json().get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for st in value.get("statuses", []):
                if st.get("status") == "failed" and st.get("id") in owner_msgs:
                    say(owner_msgs.pop(st["id"]), "Order restaurant tak nahi pohancha. Call karein: " + PHONE)
            for msg in value.get("messages", []):
                if msg["id"] not in seen:
                    seen.add(msg["id"])
                    handle(msg["from"], msg)
    return "ok"
