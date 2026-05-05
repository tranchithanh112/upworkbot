CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    upwork_url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    budget REAL,
    budget_type TEXT,
    category TEXT,
    skills TEXT,
    client_country TEXT,
    client_rating REAL,
    client_spend TEXT,
    posted_at TIMESTAMP,
    state TEXT NOT NULL DEFAULT 'new',
    proposal TEXT,
    deliverable TEXT,
    bid_amount REAL,
    telegram_msg_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS scan_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scanned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    jobs_found INTEGER,
    jobs_matched INTEGER,
    jobs_new INTEGER
);
