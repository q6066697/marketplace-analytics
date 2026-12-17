import os, sqlite3
DB_PATH = os.environ.get("EXPIM_DB", os.path.join(os.path.dirname(__file__), "expim.db"))

def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS products (
      id INTEGER PRIMARY KEY, sku TEXT UNIQUE NOT NULL, name TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS marketplaces (
      id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS marketplace_listings (
      id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id),
      marketplace_id INTEGER NOT NULL REFERENCES marketplaces(id),
      external_sku TEXT NOT NULL, UNIQUE(marketplace_id, external_sku),
      UNIQUE(product_id, marketplace_id)
    );
    CREATE TABLE IF NOT EXISTS receipts (
      id INTEGER PRIMARY KEY, date TEXT NOT NULL, product_id INTEGER NOT NULL REFERENCES products(id),
      quantity INTEGER NOT NULL CHECK(quantity > 0), unit_cost REAL NOT NULL CHECK(unit_cost >= 0),
      source TEXT NOT NULL DEFAULT 'manual', external_id TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      UNIQUE(source, external_id)
    );
    CREATE TABLE IF NOT EXISTS sales (
      id INTEGER PRIMARY KEY, date TEXT NOT NULL, marketplace_id INTEGER NOT NULL REFERENCES marketplaces(id),
      product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL CHECK(quantity > 0),
      unit_price REAL NOT NULL CHECK(unit_price >= 0), external_id TEXT, source TEXT NOT NULL DEFAULT 'manual',
      created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(source, external_id)
    );
    CREATE TABLE IF NOT EXISTS expenses (
      id INTEGER PRIMARY KEY, date TEXT NOT NULL, marketplace_id INTEGER NOT NULL REFERENCES marketplaces(id),
      product_id INTEGER NOT NULL REFERENCES products(id), sale_id INTEGER REFERENCES sales(id),
      expense_type TEXT NOT NULL, amount REAL NOT NULL CHECK(amount >= 0), source TEXT NOT NULL DEFAULT 'manual',
      external_id TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(source, external_id)
    );
    CREATE TABLE IF NOT EXISTS returns (
      id INTEGER PRIMARY KEY, date TEXT NOT NULL, marketplace_id INTEGER NOT NULL REFERENCES marketplaces(id),
      product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL CHECK(quantity > 0),
      sale_id INTEGER REFERENCES sales(id), amount REAL NOT NULL DEFAULT 0
    );
    CREATE INDEX IF NOT EXISTS idx_receipts_product_date ON receipts(product_id, date, id);
    CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(date);
    CREATE INDEX IF NOT EXISTS idx_sales_product_date ON sales(product_id, date, id);
    CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(date);
    """)
    db.commit()
    db.close()

def seed_db():
    db = get_db()
    if db.execute("SELECT COUNT(*) FROM products").fetchone()[0]:
        db.close(); return
    db.executemany("INSERT INTO products(id,sku,name) VALUES(?,?,?)",
                   [(1,"SKU-A","Товар А"),(2,"SKU-B","Товар Б")])
    db.executemany("INSERT INTO marketplaces(id,code,name) VALUES(?,?,?)",
                   [(1,"ozon","Ozon"),(2,"wb","Wildberries")])
    db.executemany("INSERT INTO marketplace_listings(product_id,marketplace_id,external_sku) VALUES(?,?,?)",
                   [(1,1,"OZN-A-001"),(1,2,"WB-A-001"),(2,1,"OZN-B-001")])
    db.executemany("INSERT INTO receipts(date,product_id,quantity,unit_cost,source) VALUES(?,?,?,?,?)",
                   [("2026-12-01",1,1,800,"seed"),("2026-12-03",1,3,1000,"seed"),("2026-12-04",2,5,600,"seed")])
    db.executemany("""INSERT INTO sales(date,marketplace_id,product_id,quantity,unit_price,source)
                      VALUES(?,?,?,?,?,?)""",
                   [("2026-12-05",1,1,2,1500,"seed"),("2026-12-06",2,1,1,1500,"seed"),("2026-12-07",1,2,2,1200,"seed")])
    db.executemany("""INSERT INTO expenses(date,marketplace_id,product_id,expense_type,amount,source)
                      VALUES(?,?,?,?,?,?)""",
                   [("2026-12-05",1,1,"Комиссия",300,"seed"),("2026-12-05",1,1,"Логистика",100,"seed"),
                    ("2026-12-05",1,1,"Реклама",150,"seed"),("2026-12-06",2,1,"Комиссия",150,"seed"),
                    ("2026-12-06",2,1,"Логистика",50,"seed"),("2026-12-06",2,1,"Реклама",100,"seed"),
                    ("2026-12-07",1,2,"Комиссия",240,"seed"),("2026-12-07",1,2,"Логистика",120,"seed"),
                    ("2026-12-07",1,2,"Реклама",80,"seed")])
    db.commit(); db.close()
