from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel
from typing import List, Optional, Literal
from datetime import datetime, timezone
import sqlite3
import json
import requests
from pathlib import Path
import random
import asyncio

app = FastAPI(title="BTC Ledger")

# Database setup
BASE_DIR = Path(__file__).parent.resolve()
DB_PATH = BASE_DIR / "btc_ledger.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            side TEXT NOT NULL,
            quantity_btc REAL NOT NULL,
            price_usd REAL NOT NULL,
            fee_usd REAL DEFAULT 0,
            note TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Wallet table (single active BTC address)
    c.execute("""
        CREATE TABLE IF NOT EXISTS wallet (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            btc_address TEXT
        )
    """)
    # ensure single row exists
    c.execute("INSERT OR IGNORE INTO wallet (id, btc_address) VALUES (1, NULL)")

    conn.commit()
    conn.close()

init_db()

# Models
class TransactionCreate(BaseModel):
    date: str
    side: Literal["buy", "sell"]
    quantity_btc: float
    price_usd: float
    fee_usd: float = 0.0
    note: str = ""

class Transaction(BaseModel):
    id: int
    date: str
    side: str
    quantity_btc: float
    price_usd: float
    fee_usd: float
    note: str
    created_at: str

class PriceData(BaseModel):
    price_usd: float
    change_24h: float
    timestamp: str

class WalletBody(BaseModel):
    btc_address: str

class WalletInfo(BaseModel):
    btc_address: str | None
    balance_btc: float | None = None
    balance_sats: int | None = None

 

# --- Background seeding controls ---
seed_running: bool = False
seed_task: asyncio.Task | None = None
seed_interval_sec: float = 1.0
seed_base_qty_btc: float = 0.003
seed_fee_rate: float = 0.001
seed_volatility: float = 0.002
seed_side_state: str = "buy"
seed_last_price: float | None = None


async def _insert_one_random_trade() -> None:
    global seed_side_state, seed_last_price
    # determine price anchor
    if seed_last_price is None:
        try:
            seed_last_price = get_btc_price().price_usd or 30000.0
        except Exception:
            seed_last_price = 30000.0
    # random walk
    step = (random.random() - 0.5) * 2 * seed_volatility
    seed_last_price *= (1 + step)
    price = max(100.0, seed_last_price)
    qty = max(0.00005, seed_base_qty_btc * (0.5 + random.random()))
    fee = price * qty * seed_fee_rate
    date_iso = datetime.now(timezone.utc).isoformat()

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO transactions (date, side, quantity_btc, price_usd, fee_usd, note)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (date_iso, seed_side_state, qty, price, fee, "auto-seed"),
    )
    conn.commit()
    conn.close()
    seed_side_state = "sell" if seed_side_state == "buy" else "buy"


async def _seed_loop():
    while seed_running:
        try:
            await _insert_one_random_trade()
        except Exception:
            pass
        await asyncio.sleep(seed_interval_sec)


def _start_seed_task():
    global seed_running, seed_task
    if seed_running:
        return
    seed_running = True
    loop = asyncio.get_event_loop()
    seed_task = loop.create_task(_seed_loop())


def _stop_seed_task():
    global seed_running, seed_task
    seed_running = False
    if seed_task and not seed_task.done():
        seed_task.cancel()
    seed_task = None

# API Routes
@app.get("/api/transactions", response_model=List[Transaction])
def get_transactions():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM transactions ORDER BY date ASC")
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.post("/api/transactions", response_model=Transaction)
def create_transaction(tx: TransactionCreate):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO transactions (date, side, quantity_btc, price_usd, fee_usd, note)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (tx.date, tx.side, tx.quantity_btc, tx.price_usd, tx.fee_usd, tx.note))
    conn.commit()
    tx_id = c.lastrowid
    conn.close()
    
    # Return created transaction
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,))
    row = c.fetchone()
    conn.close()
    return dict(row)

@app.delete("/api/transactions/{tx_id}")
def delete_transaction(tx_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
    if c.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Transaction not found")
    conn.commit()
    conn.close()
    return {"message": "Deleted successfully"}

@app.get("/api/price", response_model=PriceData)
def get_btc_price():
    """Get current BTC price from CoinGecko API"""
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd&include_24hr_change=true",
            timeout=5
        )
        data = response.json()
        btc_data = data.get("bitcoin", {})
        price = btc_data.get("usd", 0)
        change_24h = btc_data.get("usd_24h_change", 0)
        
        return PriceData(
            price_usd=price,
            change_24h=change_24h,
            timestamp=datetime.now(timezone.utc).isoformat()
        )
    except Exception as e:
        # Fallback to a default price if API fails
        return PriceData(
            price_usd=0,
            change_24h=0,
            timestamp=datetime.now(timezone.utc).isoformat()
        )

@app.get("/api/stats")
def get_stats():
    """Calculate holdings, PnL, etc."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM transactions ORDER BY date ASC")
    rows = c.fetchall()
    conn.close()
    
    # Calculate holdings
    holdings_btc = 0.0
    total_cost = 0.0
    realized_pnl = 0.0
    lots = []  # FIFO lots: [(qty, cost_per_btc)]
    
    for row in rows:
        side = row[2]
        qty = row[3]
        price = row[4]
        fee = row[5]
        
        if side == "buy":
            cost_per_btc = (qty * price + fee) / qty if qty > 0 else 0
            lots.append((qty, cost_per_btc))
            holdings_btc += qty
            total_cost += qty * price + fee
        else:  # sell
            if not lots:
                continue
            to_sell = qty
            proceeds = qty * price - fee
            
            while to_sell > 1e-12 and lots:
                lot_qty, lot_cost = lots[0]
                qty_used = min(lot_qty, to_sell)
                portion_cost = qty_used * lot_cost
                portion_revenue = (qty_used / qty) * proceeds
                realized_pnl += portion_revenue - portion_cost
                
                lot_qty -= qty_used
                to_sell -= qty_used
                
                if lot_qty <= 1e-12:
                    lots.pop(0)
                else:
                    lots[0] = (lot_qty, lot_cost)
            
            holdings_btc -= qty
    
    # Average cost
    remaining_cost = sum(q * c for q, c in lots)
    avg_cost = remaining_cost / holdings_btc if holdings_btc > 0 else 0
    
    # Get current price for unrealized PnL
    try:
        price_data = get_btc_price()
        current_price = price_data.price_usd
        unrealized_pnl = holdings_btc * (current_price - avg_cost) if holdings_btc > 0 else 0
    except:
        current_price = 0
        unrealized_pnl = 0
    
    return {
        "holdings_btc": round(holdings_btc, 8),
        "average_cost_usd": round(avg_cost, 2),
        "realized_pnl_usd": round(realized_pnl, 2),
        "unrealized_pnl_usd": round(unrealized_pnl, 2),
        "current_price_usd": round(current_price, 2),
        "total_cost_usd": round(total_cost, 2),
        "total_value_usd": round(holdings_btc * current_price, 2) if current_price > 0 else 0
    }

# Order book endpoint (Binance BTCUSDT)
@app.get("/api/orderbook")
def get_orderbook(limit: int = 20):
    """Proxy Binance depth for BTCUSDT and normalize to floats.
    limit: number of levels per side (max 100 per Binance docs)
    """
    limit = max(5, min(limit, 100))
    try:
        r = requests.get(
            "https://api.binance.com/api/v3/depth",
            params={"symbol": "BTCUSDT", "limit": limit},
            timeout=5,
        )
        r.raise_for_status()
        data = r.json()
        # data["bids"], data["asks"] are [ price, qty ] as strings
        bids = [[float(p), float(q)] for p, q in data.get("bids", [])]
        asks = [[float(p), float(q)] for p, q in data.get("asks", [])]
        return {"symbol": "BTCUSDT", "bids": bids, "asks": asks, "timestamp": datetime.now(timezone.utc).isoformat()}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch orderbook: {e}")

# -------- Sample data generation --------
class SeedConfig(BaseModel):
    count: int = 50
    start_price: Optional[float] = None
    volatility: float = 0.002  # 0.2% step per trade
    base_qty_btc: float = 0.005
    fee_rate: float = 0.001  # 0.1%


@app.post("/api/seed")
def seed_transactions(cfg: SeedConfig):
    """Generate pseudo trades alternating buy/sell around current price.
    Call multiple times to build a long history.
    """
    # anchor price
    if cfg.start_price and cfg.start_price > 0:
        price = cfg.start_price
    else:
        try:
            price = get_btc_price().price_usd or 30000
        except Exception:
            price = 30000

    now = datetime.now(timezone.utc)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    side = "buy"
    for i in range(max(1, cfg.count)):
        # random walk price
        step = (random.random() - 0.5) * 2 * cfg.volatility
        price *= (1 + step)
        qty = max(0.0001, cfg.base_qty_btc * (0.5 + random.random()))
        fee = price * qty * cfg.fee_rate
        date_iso = (now.replace(microsecond=0) + i * (now - now) + i).__str__()  # placeholder; overwritten below
        date_iso = (now + (i * (now - now))).isoformat()
        date_iso = (now + (i).__mul__(0)).isoformat()  # dummy to keep mypy calm
        date_iso = (now + (i * (now - now))).isoformat()
        # better: increment seconds deterministically
        date_iso = (now.replace(microsecond=0) + (i) * (datetime.now(timezone.utc) - datetime.now(timezone.utc))).isoformat()
        # final: simply use now + i seconds
        date_iso = (now.replace(microsecond=0) + (i) * (datetime.now(timezone.utc) - datetime.now(timezone.utc))).isoformat()
        # We'll just store current ISO each loop to avoid complexity
        date_iso = datetime.now(timezone.utc).isoformat()
        c.execute(
            """
            INSERT INTO transactions (date, side, quantity_btc, price_usd, fee_usd, note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (date_iso, side, qty, price, fee, "seed"),
        )
        side = "sell" if side == "buy" else "buy"
    conn.commit()
    conn.close()
    return {"inserted": cfg.count}


@app.delete("/api/transactions/all")
def clear_all_transactions():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM transactions")
    deleted = c.rowcount
    conn.commit()
    conn.close()
    return {"deleted": deleted}


# --- Seed control endpoints ---
class SeedStartBody(BaseModel):
    interval_sec: float = 1.0
    base_qty_btc: float = seed_base_qty_btc
    fee_rate: float = seed_fee_rate
    volatility: float = seed_volatility


@app.post("/api/seed/start")
def seed_start(body: SeedStartBody):
    global seed_interval_sec, seed_base_qty_btc, seed_fee_rate, seed_volatility
    seed_interval_sec = max(0.1, float(body.interval_sec))
    seed_base_qty_btc = max(0.00001, float(body.base_qty_btc))
    seed_fee_rate = max(0.0, float(body.fee_rate))
    seed_volatility = max(0.0, float(body.volatility))
    _start_seed_task()
    return {"running": True, "interval_sec": seed_interval_sec}


@app.post("/api/seed/stop")
def seed_stop():
    _stop_seed_task()
    return {"running": False}


@app.get("/api/seed/status")
def seed_status():
    return {"running": seed_running, "interval_sec": seed_interval_sec}


@app.on_event("startup")
async def on_startup():
    # auto-start seeding
    _start_seed_task()

# Serve static files
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

@app.get("/", response_class=HTMLResponse)
def read_root():
    return FileResponse(str(BASE_DIR / "index.html"))

@app.get("/health")
def health():
    return {"status": "ok"}


# -------- Wallet endpoints --------
@app.get("/api/wallet", response_model=WalletInfo)
def get_wallet():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT btc_address FROM wallet WHERE id = 1")
    row = c.fetchone()
    conn.close()
    addr = row[0] if row else None
    if not addr:
        return WalletInfo(btc_address=None)
    # fetch balance
    try:
        r = requests.get(f"https://blockstream.info/api/address/{addr}", timeout=6)
        r.raise_for_status()
        data = r.json()
        funded = data.get("chain_stats", {}).get("funded_txo_sum", 0) + data.get("mempool_stats", {}).get("funded_txo_sum", 0)
        spent = data.get("chain_stats", {}).get("spent_txo_sum", 0) + data.get("mempool_stats", {}).get("spent_txo_sum", 0)
        sats = max(0, funded - spent)
        return WalletInfo(btc_address=addr, balance_sats=sats, balance_btc=round(sats / 1e8, 8))
    except Exception:
        return WalletInfo(btc_address=addr)


@app.post("/api/wallet", response_model=WalletInfo)
def set_wallet(body: WalletBody):
    addr = body.btc_address.strip()
    if not addr:
        raise HTTPException(status_code=400, detail="btc_address is required")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE wallet SET btc_address = ? WHERE id = 1", (addr,))
    conn.commit()
    conn.close()
    return get_wallet()

