-- Funding rates history
CREATE TABLE IF NOT EXISTS funding_rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    funding_rate REAL NOT NULL,
    annualized_return REAL,
    collected_at REAL NOT NULL,  -- Unix timestamp
    UNIQUE(exchange, symbol, collected_at)
);

CREATE INDEX IF NOT EXISTS idx_fr_exchange_symbol
    ON funding_rates(exchange, symbol);

-- Orders
CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    strategy TEXT NOT NULL,
    market TEXT NOT NULL DEFAULT 'crypto',
    status TEXT NOT NULL DEFAULT 'idle',
    expected_profit REAL,
    expected_profit_bps REAL,
    entry_time REAL NOT NULL,
    close_time REAL,
    close_reason TEXT,
    created_at REAL NOT NULL DEFAULT (unixepoch())
);

-- Order legs
CREATE TABLE IF NOT EXISTS order_legs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL REFERENCES orders(id),
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    quantity REAL NOT NULL,
    filled_qty REAL DEFAULT 0,
    avg_fill_price REAL,
    status TEXT NOT NULL DEFAULT 'pending'
);

CREATE INDEX IF NOT EXISTS idx_legs_order ON order_legs(order_id);

-- Risk events
CREATE TABLE IF NOT EXISTS risk_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL DEFAULT (unixepoch()),
    event_type TEXT NOT NULL,
    signal_type TEXT,
    symbol TEXT,
    exchange TEXT,
    details TEXT  -- JSON
);

-- P&L snapshots
CREATE TABLE IF NOT EXISTS pnl_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL DEFAULT (unixepoch()),
    strategy TEXT NOT NULL,
    realized_pnl REAL DEFAULT 0,
    unrealized_pnl REAL DEFAULT 0,
    total_pnl REAL DEFAULT 0
);
