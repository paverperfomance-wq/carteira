from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import sqlite3, os, time
import requests

BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, "data", "carteira.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    fresh = not os.path.exists(DB_PATH)
    conn = db()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS banks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        balance REAL NOT NULL DEFAULT 0,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS debtors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        amount REAL NOT NULL,
        note TEXT DEFAULT '',
        status TEXT DEFAULT 'pendente',
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS creditors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        amount REAL NOT NULL,
        note TEXT DEFAULT '',
        due_date TEXT DEFAULT '',
        status TEXT DEFAULT 'pendente',
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS watchlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT NOT NULL,
        symbol TEXT NOT NULL,
        quantity REAL NOT NULL DEFAULT 0
    );
    """)
    if fresh:
        for t, s in [("stock","PETR4.SA"),("stock","VALE3.SA"),("stock","ITUB4.SA"),("stock","AAPL"),("crypto","BTC"),("crypto","ETH")]:
            c.execute("INSERT INTO watchlist(type,symbol,quantity) VALUES(?,?,0)", (t, s))
    conn.commit()
    conn.close()

init_db()
app = FastAPI(title="Carteira")

class ExpenseIn(BaseModel):
    date: str
    description: str
    category: str
    amount: float

class BankIn(BaseModel):
    name: str
    balance: float

class DebtorIn(BaseModel):
    name: str
    amount: float
    note: Optional[str] = ""
    status: Optional[str] = "pendente"

class CreditorIn(BaseModel):
    name: str
    amount: float
    note: Optional[str] = ""
    due_date: Optional[str] = ""
    status: Optional[str] = "pendente"

class WatchIn(BaseModel):
    type: str
    symbol: str
    quantity: Optional[float] = 0

def rows(cur):
    return [dict(r) for r in cur.fetchall()]

@app.get("/api/health")
def health():
    return {"ok": True}

# Expenses
@app.get("/api/expenses")
def list_expenses(month: Optional[str] = None):
    conn = db()
    if month:
        cur = conn.execute("SELECT * FROM expenses WHERE substr(date,1,7)=? ORDER BY date DESC, id DESC", (month,))
    else:
        cur = conn.execute("SELECT * FROM expenses ORDER BY date DESC, id DESC LIMIT 200")
    data = rows(cur)
    conn.close()
    return data

@app.post("/api/expenses")
def add_expense(e: ExpenseIn):
    conn = db()
    cur = conn.execute("INSERT INTO expenses(date,description,category,amount) VALUES(?,?,?,?)",
                       (e.date, e.description, e.category, e.amount))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return {"id": rid}

@app.delete("/api/expenses/{eid}")
def del_expense(eid: int):
    conn = db()
    conn.execute("DELETE FROM expenses WHERE id=?", (eid,))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.get("/api/expenses/summary")
def expense_summary(month: Optional[str] = None):
    conn = db()
    if month:
        cur = conn.execute("SELECT category, SUM(amount) as total FROM expenses WHERE substr(date,1,7)=? GROUP BY category ORDER BY total DESC", (month,))
    else:
        cur = conn.execute("SELECT substr(date,1,7) as month, SUM(amount) as total FROM expenses GROUP BY month ORDER BY month DESC LIMIT 12")
    data = rows(cur)
    conn.close()
    return data

# Banks
@app.get("/api/banks")
def list_banks():
    conn = db()
    data = rows(conn.execute("SELECT * FROM banks ORDER BY id DESC"))
    conn.close()
    return data

@app.post("/api/banks")
def add_bank(b: BankIn):
    conn = db()
    cur = conn.execute("INSERT INTO banks(name,balance,updated_at) VALUES(?,?,CURRENT_TIMESTAMP)", (b.name, b.balance))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return {"id": rid}

@app.put("/api/banks/{bid}")
def upd_bank(bid: int, b: BankIn):
    conn = db()
    conn.execute("UPDATE banks SET name=?, balance=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (b.name, b.balance, bid))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/banks/{bid}")
def del_bank(bid: int):
    conn = db()
    conn.execute("DELETE FROM banks WHERE id=?", (bid,))
    conn.commit()
    conn.close()
    return {"ok": True}

# Debtors
@app.get("/api/debtors")
def list_debtors():
    conn = db()
    data = rows(conn.execute("SELECT * FROM debtors ORDER BY status ASC, id DESC"))
    conn.close()
    return data

@app.post("/api/debtors")
def add_debtor(d: DebtorIn):
    conn = db()
    cur = conn.execute("INSERT INTO debtors(name,amount,note,status,updated_at) VALUES(?,?,?,?,CURRENT_TIMESTAMP)",
                       (d.name, d.amount, d.note or "", d.status or "pendente"))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return {"id": rid}

@app.put("/api/debtors/{did}")
def upd_debtor(did: int, d: DebtorIn):
    conn = db()
    conn.execute("UPDATE debtors SET name=?,amount=?,note=?,status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                 (d.name, d.amount, d.note or "", d.status or "pendente", did))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/debtors/{did}")
def del_debtor(did: int):
    conn = db()
    conn.execute("DELETE FROM debtors WHERE id=?", (did,))
    conn.commit()
    conn.close()
    return {"ok": True}

# Creditors
@app.get("/api/creditors")
def list_creditors():
    conn = db()
    data = rows(conn.execute("SELECT * FROM creditors ORDER BY status ASC, due_date ASC, id DESC"))
    conn.close()
    return data

@app.post("/api/creditors")
def add_creditor(d: CreditorIn):
    conn = db()
    cur = conn.execute("INSERT INTO creditors(name,amount,note,due_date,status,updated_at) VALUES(?,?,?,?,?,CURRENT_TIMESTAMP)",
                       (d.name, d.amount, d.note or "", d.due_date or "", d.status or "pendente"))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return {"id": rid}

@app.put("/api/creditors/{cid}")
def upd_creditor(cid: int, d: CreditorIn):
    conn = db()
    conn.execute("UPDATE creditors SET name=?,amount=?,note=?,due_date=?,status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                 (d.name, d.amount, d.note or "", d.due_date or "", d.status or "pendente", cid))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/creditors/{cid}")
def del_creditor(cid: int):
    conn = db()
    conn.execute("DELETE FROM creditors WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return {"ok": True}

# Watchlist
@app.get("/api/watchlist")
def list_watch():
    conn = db()
    data = rows(conn.execute("SELECT * FROM watchlist ORDER BY type, symbol"))
    conn.close()
    return data

@app.post("/api/watchlist")
def add_watch(w: WatchIn):
    conn = db()
    cur = conn.execute("INSERT INTO watchlist(type,symbol,quantity) VALUES(?,?,?)",
                       (w.type.lower(), w.symbol.upper().strip(), w.quantity or 0))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return {"id": rid}

@app.put("/api/watchlist/{wid}")
def upd_watch(wid: int, w: WatchIn):
    conn = db()
    conn.execute("UPDATE watchlist SET type=?, symbol=?, quantity=? WHERE id=?",
                 (w.type.lower(), w.symbol.upper().strip(), w.quantity or 0, wid))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/watchlist/{wid}")
def del_watch(wid: int):
    conn = db()
    conn.execute("DELETE FROM watchlist WHERE id=?", (wid,))
    conn.commit()
    conn.close()
    return {"ok": True}

CRYPTO_MAP = {
    "btc":"bitcoin","eth":"ethereum","sol":"solana","bnb":"binancecoin","xrp":"ripple",
    "ada":"cardano","doge":"dogecoin","usdt":"tether","usdc":"usd-coin","ton":"the-open-network",
    "matic":"matic-network","dot":"polkadot","ltc":"litecoin","link":"chainlink","avax":"avalanche-2",
    "uni":"uniswap","atom":"cosmos","near":"near","arb":"arbitrum","op":"optimism","pepe":"pepe",
    "shib":"shiba-inu","trx":"tron","etc":"ethereum-classic","fil":"filecoin","apt":"aptos","sui":"sui"
}

def yahoo_search(query: str):
    try:
        r = requests.get("https://query1.finance.yahoo.com/v1/finance/search",
                         params={"q": query, "quotesCount": 8, "newsCount": 0},
                         headers={"User-Agent":"Mozilla/5.0"}, timeout=8)
        r.raise_for_status()
        r.encoding = "utf-8"
        out = []
        for q in r.json().get("quotes", []):
            sym = q.get("symbol", "")
            out.append({"symbol": sym, "name": q.get("longname") or q.get("shortname") or "",
                        "exchange": q.get("exchange") or "", "type": "crypto" if "-USD" in sym else "stock"})
        return out
    except Exception:
        return []

def coingecko_search(query: str):
    try:
        r = requests.get("https://api.coingecko.com/api/v3/search", params={"query": query}, timeout=8)
        r.raise_for_status()
        return [{"symbol": c.get("symbol","").upper(), "name": c.get("name",""), "id": c.get("id",""), "type":"crypto"}
                for c in r.json().get("coins", [])[:8]]
    except Exception:
        return []

@app.get("/api/search")
def search(q: str, type: Optional[str] = None):
    q = (q or "").strip()
    if len(q) < 1:
        return []
    if type == "crypto":
        return coingecko_search(q)
    res = yahoo_search(q)
    if type is None:
        res = res + coingecko_search(q)[:3]
    return res

def fetch_stock(symbol: str):
    symbol = symbol.upper().strip()
    last_err = None
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        try:
            url = f"https://{host}/v8/finance/chart/{symbol}"
            r = requests.get(url, params={"interval": "1d", "range": "5d"},
                             headers={"User-Agent":"Mozilla/5.0"}, timeout=10)
            r.raise_for_status()
            r.encoding = "utf-8"
            j = r.json()
            result = (j.get("chart") or {}).get("result")
            if not result:
                last_err = "símbolo não encontrado"
                continue
            meta = result[0]["meta"]
            price = meta.get("regularMarketPrice")
            prev = meta.get("chartPreviousClose") or meta.get("previousClose") or price
            change = ((price - prev) / prev * 100) if prev else 0
            currency = meta.get("currency", "USD")
            name = meta.get("longName") or meta.get("shortName") or ""
            return {"symbol": symbol, "name": name, "price": price, "change": change, "currency": currency}
        except Exception as e:
            last_err = str(e)
    suggestion = None
    hits = yahoo_search(symbol)
    for h in hits:
        if h["type"] == "stock":
            suggestion = h["symbol"]
            break
    return {"symbol": symbol, "price": None, "change": 0, "currency": "",
            "error": "Símbolo não encontrado", "suggestion": suggestion}

def fetch_crypto(symbol: str):
    sym = symbol.lower().strip()
    cid = CRYPTO_MAP.get(sym, sym)
    try:
        r = requests.get("https://api.coingecko.com/api/v3/simple/price",
                         params={"ids": cid, "vs_currencies": "usd,brl", "include_24hr_change": "true"}, timeout=10)
        r.raise_for_status()
        j = r.json()
        if cid in j:
            d = j[cid]
            return {"symbol": symbol.upper(), "price": d.get("usd"), "price_brl": d.get("brl"),
                    "change": d.get("usd_24h_change") or 0, "currency": "USD"}
    except Exception:
        pass
    q = fetch_stock(symbol.upper().strip() + "-USD")
    if q.get("price") is not None:
        q["symbol"] = symbol.upper()
        q.pop("error", None)
        q.pop("suggestion", None)
        try:
            brl = fetch_stock("BRL=X")
            if brl.get("price"):
                q["price_brl"] = q["price"] * brl["price"]
        except Exception:
            pass
        return q
    suggestion = None
    for c in coingecko_search(symbol):
        if c.get("id"):
            suggestion = c["symbol"]
            break
    return {"symbol": symbol.upper(), "price": None, "change": 0, "currency": "USD",
            "error": "Moeda não encontrada", "suggestion": suggestion}

@app.get("/api/quotes")
def quotes():
    conn = db()
    items = rows(conn.execute("SELECT * FROM watchlist ORDER BY type, symbol"))
    conn.close()
    out = []
    for it in items:
        if it["type"] == "crypto":
            q = fetch_crypto(it["symbol"])
        else:
            q = fetch_stock(it["symbol"])
        q["id"] = it["id"]
        q["type"] = it["type"]
        q["quantity"] = it["quantity"]
        q["total"] = (q.get("price") or 0) * (it["quantity"] or 0)
        out.append(q)
    return out

@app.get("/api/summary")
def summary():
    conn = db()
    banks = conn.execute("SELECT COALESCE(SUM(balance),0) as t FROM banks").fetchone()["t"]
    debtors = conn.execute("SELECT COALESCE(SUM(amount),0) as t FROM debtors WHERE status='pendente'").fetchone()["t"]
    creditors = conn.execute("SELECT COALESCE(SUM(amount),0) as t FROM creditors WHERE status='pendente'").fetchone()["t"]
    month = time.strftime("%Y-%m")
    expenses_month = conn.execute("SELECT COALESCE(SUM(amount),0) as t FROM expenses WHERE substr(date,1,7)=?", (month,)).fetchone()["t"]
    conn.close()
    return {"banks_total": banks, "debtors_pending": debtors, "creditors_pending": creditors, "expenses_month": expenses_month, "month": month}

# Static
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

@app.get("/")
def index():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"))
