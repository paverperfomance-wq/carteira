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
    CREATE TABLE IF NOT EXISTS watchlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT NOT NULL,
        symbol TEXT NOT NULL,
        quantity REAL NOT NULL DEFAULT 0
    );
    """)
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

@app.delete("/api/watchlist/{wid}")
def del_watch(wid: int):
    conn = db()
    conn.execute("DELETE FROM watchlist WHERE id=?", (wid,))
    conn.commit()
    conn.close()
    return {"ok": True}

# Market quotes
def fetch_stock(symbol: str):
    # Yahoo Finance chart endpoint
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {"interval": "1d", "range": "1d"}
    r = requests.get(url, params=params, headers={"User-Agent":"Mozilla/5.0"}, timeout=10)
    r.raise_for_status()
    j = r.json()
    meta = j["chart"]["result"][0]["meta"]
    price = meta.get("regularMarketPrice")
    prev = meta.get("chartPreviousClose") or meta.get("previousClose") or price
    change = ((price - prev) / prev * 100) if prev else 0
    currency = meta.get("currency", "USD")
    return {"symbol": symbol.upper(), "price": price, "change": change, "currency": currency}

def fetch_crypto(symbol: str):
    # symbol expected like BTC, ETH; map to coingecko ids via simple search-less map + fallback
    sym = symbol.lower()
    mapping = {
        "btc":"bitcoin","eth":"ethereum","sol":"solana","bnb":"binancecoin","xrp":"ripple",
        "ada":"cardano","doge":"dogecoin","usdt":"tether","usdc":"usd-coin","brl":"brazilian-real"
    }
    cid = mapping.get(sym, sym)
    url = "https://api.coingecko.com/api/v3/simple/price"
    params = {"ids": cid, "vs_currencies": "usd,brl", "include_24hr_change": "true"}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    j = r.json()
    if cid not in j:
        # try as id directly with symbol search not available; return basic
        return {"symbol": symbol.upper(), "price": None, "change": 0, "currency": "USD", "error": "não encontrado"}
    d = j[cid]
    return {"symbol": symbol.upper(), "price": d.get("usd"), "price_brl": d.get("brl"), "change": d.get("usd_24h_change") or 0, "currency": "USD"}

@app.get("/api/quotes")
def quotes():
    conn = db()
    items = rows(conn.execute("SELECT * FROM watchlist ORDER BY type, symbol"))
    conn.close()
    out = []
    for it in items:
        try:
            if it["type"] == "crypto":
                q = fetch_crypto(it["symbol"])
            else:
                q = fetch_stock(it["symbol"])
            q["id"] = it["id"]
            q["type"] = it["type"]
            q["quantity"] = it["quantity"]
            q["total"] = (q.get("price") or 0) * (it["quantity"] or 0)
            out.append(q)
        except Exception as e:
            out.append({"id": it["id"], "type": it["type"], "symbol": it["symbol"], "quantity": it["quantity"], "price": None, "change": 0, "currency": "", "total": 0, "error": str(e)[:120]})
    return out

@app.get("/api/summary")
def summary():
    conn = db()
    banks = conn.execute("SELECT COALESCE(SUM(balance),0) as t FROM banks").fetchone()["t"]
    debtors = conn.execute("SELECT COALESCE(SUM(amount),0) as t FROM debtors WHERE status='pendente'").fetchone()["t"]
    month = time.strftime("%Y-%m")
    expenses_month = conn.execute("SELECT COALESCE(SUM(amount),0) as t FROM expenses WHERE substr(date,1,7)=?", (month,)).fetchone()["t"]
    conn.close()
    return {"banks_total": banks, "debtors_pending": debtors, "expenses_month": expenses_month, "month": month}

# Static
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

@app.get("/")
def index():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"))
