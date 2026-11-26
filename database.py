import sqlite3
import os
from config import ADMIN_ID

# Initialize DB
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "otp_bot_final.db")
db = sqlite3.connect(db_path, check_same_thread=False, timeout=20)
db.execute("PRAGMA journal_mode=WAL;")
cur = db.cursor()

def setup_db():
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        balance INTEGER DEFAULT 0,
        referred_by INTEGER,
        total_deposited INTEGER DEFAULT 0,
        joined_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        banned INTEGER DEFAULT 0,
        discount INTEGER DEFAULT 0,
        terms_accepted INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS stock (
        phone TEXT PRIMARY KEY,
        session_file TEXT,
        country_name TEXT,
        country_icon TEXT DEFAULT '🌍',
        account_year INTEGER,
        category TEXT DEFAULT 'Good',
        price INTEGER,
        available INTEGER DEFAULT 1,
        twofa TEXT DEFAULT 'None',
        added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS auto_prices (
        country TEXT,
        year TEXT,
        price INTEGER,
        PRIMARY KEY (country, year)
    );
    CREATE TABLE IF NOT EXISTS deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount INTEGER,
        method_name TEXT,
        status TEXT, 
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS upi_orders (
        order_id TEXT PRIMARY KEY,
        user_id INTEGER,
        amount INTEGER,
        status TEXT,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        country TEXT,
        year INTEGER,
        price INTEGER,
        phone TEXT,
        otp TEXT,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS custom_payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        caption TEXT,
        qr_file_id TEXT
    );
    CREATE TABLE IF NOT EXISTS admins (
        user_id INTEGER PRIMARY KEY,
        p_add_stock INTEGER DEFAULT 0,
        p_manage_stock INTEGER DEFAULT 0,
        p_stats INTEGER DEFAULT 0,
        p_bal INTEGER DEFAULT 0,
        p_settings INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS custom_countries (
        name TEXT PRIMARY KEY,
        code TEXT,
        flag TEXT
    );
    CREATE TABLE IF NOT EXISTS smm_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        server INTEGER DEFAULT 1,
        service_id INTEGER,
        service_name TEXT,
        target_link TEXT,
        quantity INTEGER,
        price REAL,
        smm_order_id TEXT,
        status TEXT DEFAULT 'Pending',
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS source_codes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        description TEXT,
        price REAL,
        file_content TEXT,
        available INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS panels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        description TEXT,
        price REAL,
        panel_content TEXT,
        available INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS redeemed_transactions (
        email_msg_id TEXT PRIMARY KEY,
        utr TEXT,
        txn_id TEXT,
        amount REAL,
        user_id INTEGER,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_redeemed_utr ON redeemed_transactions(utr);
    CREATE INDEX IF NOT EXISTS idx_redeemed_txn ON redeemed_transactions(txn_id);
    """)
    db.commit()

setup_db()

# ================= HELPER FUNCTIONS =================
def is_bot_online():
    res = cur.execute("SELECT value FROM settings WHERE key='bot_status'").fetchone()
    return res[0] == 'on' if res else True

def is_admin(uid):
    if uid == ADMIN_ID: return True
    row = cur.execute("SELECT user_id FROM admins WHERE user_id=?", (uid,)).fetchone()
    return bool(row)

def has_perm(uid, perm):
    if uid == ADMIN_ID: return True
    row = cur.execute(f"SELECT {perm} FROM admins WHERE user_id=?", (uid,)).fetchone()
    return bool(row and row[0] == 1)

def ensure_user(uid):
    cur.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (uid,))
    db.commit()

def get_usdt_rate():
    res = cur.execute("SELECT value FROM settings WHERE key='usdt_rate'").fetchone()
    try: return float(res[0]) if res else 94.0
    except: return 94.0

def get_support_url():
    res = cur.execute("SELECT value FROM settings WHERE key='support_url'").fetchone()
    url = res[0].strip() if res and res[0] else "https://t.me/OX_OWNER"
    if url.startswith("@"):
        url = "https://t.me/" + url[1:]
    elif not url.startswith(("http://", "https://")):
        url = "https://" + url.lstrip("/")
    return url

def get_upi_id():
    from config import UPI_ID
    res = cur.execute("SELECT value FROM settings WHERE key='upi_id'").fetchone()
    return res[0].strip() if res and res[0] and res[0].strip() else UPI_ID

def set_upi_id(upi_id):
    clean = str(upi_id or "").strip()
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('upi_id', ?)", (clean,))
    db.commit()

def set_support_url(url):
    clean = str(url or "").strip()
    if clean.startswith("@"):
        clean = "https://t.me/" + clean[1:]
    elif clean and not clean.startswith(("http://", "https://")):
        clean = "https://" + clean.lstrip("/")
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('support_url', ?)", (clean,))
    db.commit()

def to_usd(inr):
    return round(inr / get_usdt_rate(), 2)

def is_user_banned(uid):
    res = cur.execute("SELECT banned FROM users WHERE user_id=?", (uid,)).fetchone()
    return res and res[0] == 1

def update_balance(uid, amount):
    cur.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, uid))
    db.commit()

COUNTRY_CODES = {
    '1': ('USA/Canada', '🇺🇸'), '7': ('Russia', '🇷🇺'), '20': ('Egypt', '🇪🇬'),
    '27': ('South Africa', '🇿🇦'), '31': ('Netherlands', '🇳🇱'), '32': ('Belgium', '🇧🇪'),
    '33': ('France', '🇫🇷'), '34': ('Spain', '🇪🇸'), '39': ('Italy', '🇮🇹'), 
    '44': ('UK', '🇬🇧'), '46': ('Sweden', '🇸🇪'), '48': ('Poland', '🇵🇱'),
    '49': ('Germany', '🇩🇪'), '51': ('Peru', '🇵🇪'), '52': ('Mexico', '🇲🇽'),
    '54': ('Argentina', '🇦🇷'), '55': ('Brazil', '🇧🇷'), '56': ('Chile', '🇨🇱'),
    '57': ('Colombia', '🇨🇴'), '58': ('Venezuela', '🇻🇪'), '60': ('Malaysia', '🇲🇾'),
    '61': ('Australia', '🇦🇺'), '62': ('Indonesia', '🇮🇩'), '63': ('Philippines', '🇵🇭'), 
    '66': ('Thailand', '🇹🇭'), '84': ('Vietnam', '🇻🇳'), '86': ('China', '🇨🇳'), 
    '90': ('Turkey', '🇹🇷'), '91': ('India', '🇮🇳'), '92': ('Pakistan', '🇵🇰'), 
    '93': ('Afghanistan', '🇦🇫'), '94': ('Sri Lanka', '🇱🇰'), '95': ('Myanmar', '🇲🇲'),
    '98': ('Iran', '🇮🇷'), '212': ('Morocco', '🇲🇦'), '213': ('Algeria', '🇩🇿'),
    '234': ('Nigeria', '🇳🇬'), '254': ('Kenya', '🇰🇪'), '255': ('Tanzania', '🇹🇿'),
    '380': ('Ukraine', '🇺🇦'), '880': ('Bangladesh', '🇧🇩'), '964': ('Iraq', '🇮🇶'),
    '966': ('Saudi Arabia', '🇸🇦'), '971': ('UAE', '🇦🇪'), '998': ('Uzbekistan', '🇺🇿')
}

def get_flag_by_country_name(name):
    if not name: return "🌍"
    for code, (c_name, c_flag) in COUNTRY_CODES.items():
        if c_name == name: return c_flag
    try:
        row = cur.execute("SELECT flag FROM custom_countries WHERE name=?", (name,)).fetchone()
        if row and row[0]: return row[0]
        import re
        clean = re.sub(r'\s*\(.*?\)', '', name).strip()
        if clean != name:
            row = cur.execute("SELECT flag FROM custom_countries WHERE name=?", (clean,)).fetchone()
            if row and row[0]: return row[0]
    except: pass
    return "🌍"

def get_country_info(phone):
    phone = str(phone).replace(' ', '').replace('+', '')
    if not phone: return "Unknown", "🌍"
    
    try:
        customs = cur.execute("SELECT code, name, flag FROM custom_countries").fetchall()
        customs.sort(key=lambda x: len(x[0]), reverse=True)
        for code, name, flag in customs:
            if phone.startswith(code): return name, flag
    except: pass

    for length in (3, 2, 1):
        prefix = phone[:length]
        if prefix in COUNTRY_CODES: return COUNTRY_CODES[prefix]
    return "Unknown", "🌍"

def get_bot_mode():
    res = cur.execute("SELECT value FROM settings WHERE key='bot_mode'").fetchone()
    if res and res[0] in ('manual', 'panel', 'hybrid'):
        return res[0]
    return os.getenv("BOT_MODE", "manual").strip().lower()

def set_bot_mode(mode):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('bot_mode', ?)", (mode,))
    db.commit()

def get_lzt_key():
    res = cur.execute("SELECT value FROM settings WHERE key='lzt_api_key'").fetchone()
    if res and res[0]:
        return res[0].strip()
    return os.getenv("LZT_API_KEY", "").strip()

def set_lzt_key(key):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('lzt_api_key', ?)", (key.strip(),))
    db.commit()

def get_rub_rate():
    res = cur.execute("SELECT value FROM settings WHERE key='rub_rate'").fetchone()
    if res and res[0]:
        try: return float(res[0])
        except: pass
    try: return float(os.getenv("RUB_RATE", "1.15"))
    except: return 1.15

def set_rub_rate(rate):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('rub_rate', ?)", (str(rate),))
    db.commit()

def get_lzt_margin():
    res = cur.execute("SELECT value FROM settings WHERE key='lzt_margin'").fetchone()
    if res and res[0]:
        try: return float(res[0])
        except: pass
    try: return float(os.getenv("LZT_MARGIN", "25.0"))
    except: return 25.0

def set_lzt_margin(margin):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('lzt_margin', ?)", (str(margin),))
    db.commit()

def get_panel_price(country, year, lzt_price_rub=0, mode='bulk'):
    import re
    candidates = [country]
    if '(' in country:
        candidates.append(re.sub(r'\s*\(.*?\)', '', country).strip())
    if ' & ' in country:
        candidates.append(country.replace(' & ', ' and '))
    elif ' and ' in country:
        candidates.append(country.replace(' and ', ' & '))

    # 1. If mode == 'spam', return exact Spam price from auto_prices if set
    if mode == 'spam':
        for c in candidates:
            spam_row = cur.execute("SELECT price FROM auto_prices WHERE country=? AND year='Spam'", (c,)).fetchone()
            if spam_row and spam_row[0] and spam_row[0] > 0:
                return int(spam_row[0])

    # 2. Check explicit custom price for this specific (country, year)
    for c in candidates:
        row = cur.execute("SELECT price FROM auto_prices WHERE country=? AND year=?", (c, str(year))).fetchone()
        if row and row[0] and row[0] > 0:
            base = int(row[0])
            if mode == 'spam':
                return max(int(base * 0.55), 15)
            elif mode == 'premium':
                return base + 150
            return base

    # 3. Check base country price (Common / ALL / 2026 / Fresh)
    base_price = None
    for c in candidates:
        row_all = cur.execute("SELECT price FROM auto_prices WHERE country=? AND year IN ('Common', 'ALL', '2026', 'Fresh')", (c,)).fetchone()
        if row_all and row_all[0] and row_all[0] > 0:
            base_price = int(row_all[0])
            break

    # Aged year price additions (if no explicit year price is set)
    YEAR_ADDITIONS = {
        2026: 0,
        2025: 25,
        2024: 55,
        2023: 85,
        2022: 125,
        2021: 175,
        2020: 230,
        2019: 290,
        2018: 350,
        2017: 420
    }

    try: y_int = int(year)
    except: y_int = 2026

    if base_price is not None:
        add_amount = YEAR_ADDITIONS.get(y_int, 0 if y_int >= 2026 else (2026 - y_int) * 60)
        total = base_price + add_amount
        if mode == 'spam':
            return max(int(total * 0.55), 15)
        elif mode == 'premium':
            return total + 150
        return total

    # 4. Fallback to dynamic calculation from LZT RUB price if no base price is found
    rub_rate = get_rub_rate()
    margin = get_lzt_margin()
    inr_cost = lzt_price_rub * rub_rate
    calculated = round(inr_cost + margin)
    final_p = max(int(calculated), 25)
    if mode == 'spam':
        return max(int(final_p * 0.55), 15)
    elif mode == 'premium':
        return final_p + 150
    return final_p

def get_change_number_fee():
    res = cur.execute("SELECT value FROM settings WHERE key='change_number_fee'").fetchone()
    try:
        return int(res[0]) if res and res[0] is not None else 10
    except:
        return 10

def set_change_number_fee(fee):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('change_number_fee', ?)", (str(fee),))
    db.commit()

def normalize_fsub_channel(raw_ch):
    ch = str(raw_ch or "").strip()
    if not ch or ch.startswith("<"):
        return ""
    if "t.me/" in ch:
        part = ch.split("t.me/", 1)[1].split("?", 1)[0].strip("/")
        if part and not part.startswith("+") and "/" not in part:
            ch = "@" + part
        else:
            return ""
    if ch.startswith("-"):
        return ch if ch[1:].isdigit() else ""
    if ch.startswith("@"):
        handle = ch[1:]
        return ch if handle and all(c.isalnum() or c == "_" for c in handle) else ""
    if ch.isdigit():
        return ch
    if all(c.isalnum() or c == "_" for c in ch):
        return "@" + ch
    return ""

def normalize_join_url(raw_url):
    url = str(raw_url or "").strip()
    if not url or url.startswith("<"):
        return ""
    if url.startswith("@"):
        return "https://t.me/" + url[1:]
    if url.startswith("t.me/") or url.startswith("telegram.me/"):
        return "https://" + url
    if url.startswith(("http://", "https://")):
        return url
    return ""

def get_fsub_status():
    res = cur.execute("SELECT value FROM settings WHERE key='fsub_status'").fetchone()
    return res[0].strip().lower() if res and res[0] else 'on'

def set_fsub_status(status):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_status', ?)", (str(status).strip().lower(),))
    db.commit()

def _get_raw_fsub_channels():
    res = cur.execute("SELECT value FROM settings WHERE key='fsub_channels'").fetchone()
    if res and res[0] is not None:
        val = res[0].strip()
        if not val:
            return []
        return [c.strip() for c in val.split(",") if c.strip()]
    raw = os.getenv("CHECK_CHANNELS", "")
    return [c.strip() for c in raw.split(",") if c.strip()]

def _get_raw_fsub_urls():
    res = cur.execute("SELECT value FROM settings WHERE key='fsub_urls'").fetchone()
    if res and res[0] is not None:
        val = res[0].strip()
        if not val:
            return []
        return [u.strip() for u in val.split(",") if u.strip()]
    raw = os.getenv("JOIN_URLS", "")
    return [u.strip() for u in raw.split(",") if u.strip()]

def get_fsub_pairs():
    """Return index-aligned [(channel_id_or_username, join_url), ...] without dropping mismatched entries."""
    raw_chs = _get_raw_fsub_channels()
    raw_urls = _get_raw_fsub_urls()
    pairs = []
    for i, raw_ch in enumerate(raw_chs):
        ch = normalize_fsub_channel(raw_ch)
        if not ch:
            continue
        url = normalize_join_url(raw_urls[i]) if i < len(raw_urls) else ""
        if not url:
            if ch.startswith("@"):
                url = "https://t.me/" + ch[1:]
            else:
                url = get_support_url()
        pairs.append((ch, url))
    return pairs

def get_fsub_channels():
    return [ch for ch, _ in get_fsub_pairs()]

def get_fsub_urls():
    pairs = get_fsub_pairs()
    if pairs:
        return [u for _, u in pairs]
    raw_urls = _get_raw_fsub_urls()
    return [u for u in (normalize_join_url(x) for x in raw_urls) if u]

def set_fsub_data(channels_list, urls_list):
    clean_chs = []
    clean_urls = []
    for i, raw_ch in enumerate(channels_list):
        ch = normalize_fsub_channel(raw_ch)
        if not ch:
            continue
        url = normalize_join_url(urls_list[i]) if i < len(urls_list) else ""
        if not url and ch.startswith("@"):
            url = "https://t.me/" + ch[1:]
        clean_chs.append(ch)
        clean_urls.append(url or get_support_url())
    ch_str = ",".join(clean_chs)
    url_str = ",".join(clean_urls)
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_channels', ?)", (ch_str,))
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_urls', ?)", (url_str,))
    db.commit()

def add_fsub_channel(channel_id, join_url):
    pairs = get_fsub_pairs()
    ch = normalize_fsub_channel(channel_id)
    if not ch:
        return False
    url = normalize_join_url(join_url)
    if not url:
        if ch.startswith("@"):
            url = "https://t.me/" + ch[1:]
        else:
            return False
    chs = [c for c, _ in pairs]
    urls = [u for _, u in pairs]
    chs.append(ch)
    urls.append(url)
    set_fsub_data(chs, urls)
    return True

def remove_fsub_channel(index):
    pairs = get_fsub_pairs()
    if 0 <= index < len(pairs):
        pairs.pop(index)
        set_fsub_data([c for c, _ in pairs], [u for _, u in pairs])

def get_log_channels_db():
    res = cur.execute("SELECT value FROM settings WHERE key='log_channels'").fetchone()
    if res and res[0] is not None:
        val = res[0].strip()
        if not val: return []
        out = []
        for c in val.split(","):
            c = c.strip()
            if c:
                try: out.append(int(c))
                except: out.append(c)
        return out
    from config import LOG_CHANNELS
    return LOG_CHANNELS

def set_log_channels_db(channels_list):
    ch_str = ",".join([str(c).strip() for c in channels_list if str(c).strip()])
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('log_channels', ?)", (ch_str,))
    db.commit()

def add_log_channel_db(channel_id):
    chs = get_log_channels_db()
    c_str = str(channel_id).strip()
    try: val = int(c_str)
    except: val = c_str
    if val not in chs:
        chs.append(val)
        set_log_channels_db(chs)

def remove_log_channel_db(channel_id):
    chs = get_log_channels_db()
    c_str = str(channel_id).strip()
    chs = [c for c in chs if str(c) != c_str]
    set_log_channels_db(chs)

def get_start_image_url():
    res = cur.execute("SELECT value FROM settings WHERE key='start_image'").fetchone()
    if res and res[0]:
        return res[0].strip()
    return "https://yukiapi.site/file/0z3Q9oA9"

def set_start_image_url(url):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('start_image', ?)", (url.strip(),))
    db.commit()

def get_source_codes():
    rows = cur.execute("SELECT id, title, description, price, file_content, available FROM source_codes WHERE available=1").fetchall()
    if not rows:
        defaults = [
            ("Main Store Bot (Full Modular Code)", "Complete full modular bot source code with OTP buying, SMM services, panels & instant delivery.", 500.0, "https://github.com/SUDEEPBOTS/Numbott"),
            ("OTP & SMM Bot Source Code", "Complete Python Telethon based automated OTP & SMM bot source code.", 299.0, "https://github.com/SUDEEPBOTS/Numbott")
        ]
        for t, d, p, f in defaults:
            cur.execute("INSERT INTO source_codes (title, description, price, file_content) VALUES (?,?,?,?)", (t, d, p, f))
        db.commit()
        rows = cur.execute("SELECT id, title, description, price, file_content, available FROM source_codes WHERE available=1").fetchall()
    return rows

def get_panels():
    rows = cur.execute("SELECT id, title, description, price, panel_content, available FROM panels WHERE available=1").fetchall()
    if not rows:
        defaults = [
            ("VIP SMM Panel (Server 1)", "High-speed VIP SMM reseller panel with instant order delivery and auto balance top-up.", 399.0, "https://fathersmm.com"),
            ("Budget SMM Panel (Server 2 - Cheap)", "Cheapest global SMM panel with over 1500+ bulk services and lowest wholesale rates.", 399.0, "https://best-smm.com")
        ]
        for t, d, p, f in defaults:
            cur.execute("INSERT INTO panels (title, description, price, panel_content) VALUES (?,?,?,?)", (t, d, p, f))
        db.commit()
        rows = cur.execute("SELECT id, title, description, price, panel_content, available FROM panels WHERE available=1").fetchall()
    return rows

def is_payment_redeemed_db(email_msg_id=None, utr=None, txn_id=None):
    if email_msg_id and str(email_msg_id).strip():
        r = cur.execute("SELECT 1 FROM redeemed_transactions WHERE email_msg_id=?", (str(email_msg_id).strip(),)).fetchone()
        if r: return True
    if utr and str(utr).strip():
        u_str = str(utr).strip()
        r = cur.execute("SELECT 1 FROM redeemed_transactions WHERE utr=?", (u_str,)).fetchone()
        if r: return True
        r = cur.execute("SELECT 1 FROM deposits WHERE utr=? AND status='approved'", (u_str,)).fetchone()
        if r: return True
    if txn_id and str(txn_id).strip():
        t_str = str(txn_id).strip()
        r = cur.execute("SELECT 1 FROM redeemed_transactions WHERE txn_id=?", (t_str,)).fetchone()
        if r: return True
        r = cur.execute("SELECT 1 FROM deposits WHERE utr=? AND status='approved'", (t_str,)).fetchone()
        if r: return True
    return False

def record_redeemed_payment_db(email_msg_id, utr, txn_id, amount, user_id):
    try:
        cur.execute("""
            INSERT OR REPLACE INTO redeemed_transactions (email_msg_id, utr, txn_id, amount, user_id)
            VALUES (?, ?, ?, ?, ?)
        """, (email_msg_id or "", utr or "", txn_id or "", amount, user_id))
        db.commit()
    except Exception as e:
        logger.error(f"Error recording redeemed payment: {e}")
