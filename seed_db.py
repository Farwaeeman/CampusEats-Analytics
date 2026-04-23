"""
CampusEats Analytics — Database Seed Script
Run once to create and populate campuseats.db
Usage:  python seed_db.py
"""

import sqlite3
import random
from datetime import datetime, timedelta
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "campuseats.db")


def seed():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # ── Schema ─────────────────────────────────────────────
    c.executescript("""
    PRAGMA journal_mode=WAL;

    CREATE TABLE IF NOT EXISTS categories (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT NOT NULL UNIQUE,
        color_hex  TEXT DEFAULT '#64748b',
        icon       TEXT DEFAULT '🍽️',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS locations (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT NOT NULL UNIQUE,
        zone       TEXT,
        capacity   INTEGER DEFAULT 100,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS products (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT NOT NULL,
        category_id INTEGER REFERENCES categories(id),
        price       REAL NOT NULL CHECK(price > 0),
        cost        REAL NOT NULL CHECK(cost > 0),
        stock_qty   INTEGER DEFAULT 0,
        is_active   INTEGER DEFAULT 1,
        created_at  TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS customers (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT NOT NULL,
        email      TEXT UNIQUE,
        location_id INTEGER REFERENCES locations(id),
        joined_at  TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS orders (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER REFERENCES customers(id),
        location_id INTEGER REFERENCES locations(id),
        total_amount REAL NOT NULL,
        status      TEXT DEFAULT 'completed' CHECK(status IN ('completed','pending','cancelled','refunded')),
        rating      INTEGER CHECK(rating BETWEEN 1 AND 5),
        ordered_at  TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id   INTEGER REFERENCES orders(id),
        product_id INTEGER REFERENCES products(id),
        quantity   INTEGER NOT NULL,
        unit_price REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS daily_targets (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        target_date TEXT UNIQUE,
        revenue_target REAL DEFAULT 5000,
        orders_target  INTEGER DEFAULT 80
    );
    """)

    # ── Seed reference data ─────────────────────────────────
    categories = [
        ("Burger",  "#ef4444", "🍔"),
        ("Pizza",   "#8b5cf6", "🍕"),
        ("Dessert", "#ec4899", "🧁"),
        ("Drinks",  "#06b6d4", "🥤"),
        ("Sushi",   "#f59e0b", "🍱"),
        ("Salad",   "#10b981", "🥗"),
        ("Wraps",   "#f97316", "🌯"),
        ("Pasta",   "#6366f1", "🍝"),
    ]
    c.executemany(
        "INSERT OR IGNORE INTO categories (name, color_hex, icon) VALUES (?,?,?)",
        categories,
    )

    locations_data = [
        ("Central Hub",   "North Zone",  200),
        ("East Campus",   "East Zone",   150),
        ("North Campus",  "North Zone",  120),
        ("South Campus",  "South Zone",  180),
        ("West Campus",   "West Zone",   100),
    ]
    c.executemany(
        "INSERT OR IGNORE INTO locations (name, zone, capacity) VALUES (?,?,?)",
        locations_data,
    )
    conn.commit()

    # Fetch IDs
    cat_ids  = {r[0]: r[1] for r in c.execute("SELECT name, id FROM categories")}
    loc_ids  = {r[0]: r[1] for r in c.execute("SELECT name, id FROM locations")}

    # ── Products ────────────────────────────────────────────
    products = [
        ("Classic Smash Burger",  "Burger",  12.99, 4.50, 120),
        ("BBQ Bacon Stack",       "Burger",  15.49, 5.80, 80),
        ("Spicy Crispy Chicken",  "Burger",  13.99, 4.90, 95),
        ("Veggie Delight",        "Burger",  11.49, 3.80, 60),
        ("Margherita Royale",     "Pizza",   14.99, 5.20, 70),
        ("Pepperoni Inferno",     "Pizza",   16.99, 6.10, 85),
        ("BBQ Pulled Pork",       "Pizza",   17.49, 6.40, 55),
        ("Truffle Mushroom",      "Pizza",   18.99, 7.00, 40),
        ("Tiramisu Cup",          "Dessert",  5.99, 1.80, 150),
        ("Lava Brownie",          "Dessert",  6.49, 2.00, 120),
        ("Mango Cheesecake",      "Dessert",  6.99, 2.20, 90),
        ("Cold Brew Classic",     "Drinks",   4.49, 0.90, 300),
        ("Matcha Latte",          "Drinks",   5.49, 1.20, 200),
        ("Passion Fruit Smoothie","Drinks",   5.99, 1.50, 180),
        ("Sparkling Lemonade",    "Drinks",   3.99, 0.80, 250),
        ("Salmon Nigiri Set",     "Sushi",   18.99, 7.50, 45),
        ("Spicy Tuna Roll",       "Sushi",   16.49, 6.20, 50),
        ("Dragon Roll",           "Sushi",   19.99, 8.00, 35),
        ("Caesar Supreme",        "Salad",    9.99, 3.20, 80),
        ("Thai Mango Salad",      "Salad",   10.49, 3.50, 65),
        ("Chicken Shawarma",      "Wraps",   11.99, 4.00, 90),
        ("Falafel Wrap",          "Wraps",   10.99, 3.60, 75),
        ("Carbonara Classic",     "Pasta",   13.99, 4.80, 60),
        ("Pesto Fusilli",         "Pasta",   12.99, 4.20, 70),
    ]
    c.executemany(
        "INSERT OR IGNORE INTO products (name, category_id, price, cost, stock_qty) "
        "VALUES (?, ?, ?, ?, ?)",
        [(n, cat_ids[cat], p, cost, stk) for n, cat, p, cost, stk in products],
    )

    # ── Customers ───────────────────────────────────────────
    first_names = ["Amir","Zara","Carlos","Priya","James","Fatima","Liang","Sofia",
                   "Ahmed","Maya","Omar","Nina","Raj","Elena","Kwame","Yuki",
                   "Ibrahim","Chloe","Diego","Ananya","Wei","Layla","Kofi","Mia"]
    last_names  = ["Khan","Malik","Rodriguez","Sharma","Okonkwo","Al-Rashid","Chen",
                   "Rossi","Hassan","Patel","Nkrumah","Petrov","Gupta","Tanaka",
                   "Mensah","Ferreira","Abbas","Martin","Nakamura","Singh"]
    loc_list = list(loc_ids.values())
    rng = random.Random(42)

    for i in range(1, 251):
        fname = rng.choice(first_names)
        lname = rng.choice(last_names)
        email = f"{fname.lower()}.{lname.lower()}{i}@campus.edu"
        joined = datetime(2023, 1, 1) + timedelta(days=rng.randint(0, 365))
        loc    = rng.choice(loc_list)
        try:
            c.execute("INSERT INTO customers (name, email, location_id, joined_at) VALUES (?,?,?,?)",
                      (f"{fname} {lname}", email, loc, joined.strftime("%Y-%m-%d")))
        except sqlite3.IntegrityError:
            pass

    conn.commit()

    # ── Orders ──────────────────────────────────────────────
    cust_ids = [r[0] for r in c.execute("SELECT id FROM customers")]
    prod_rows = c.execute("SELECT id, category_id, price FROM products").fetchall()

    status_weights = [("completed", .82), ("pending", .06),
                      ("cancelled", .07), ("refunded", .05)]
    statuses  = [s for s, w in status_weights for _ in range(int(w * 100))]

    start = datetime(2024, 1, 1)
    end   = datetime(2024, 12, 31)

    # Clear existing to avoid duplication on re-seed
    c.execute("DELETE FROM order_items")
    c.execute("DELETE FROM orders")

    order_rows = []
    item_rows  = []
    oid        = 1

    for day_offset in range((end - start).days + 1):
        day = start + timedelta(days=day_offset)
        # Weekends busier; lunch/dinner peaks
        base_orders = rng.randint(12, 22)
        if day.weekday() >= 5:
            base_orders = rng.randint(18, 32)
        # Inject anomalies
        if day.month == 6 and day.day in range(10, 20):
            base_orders = rng.randint(35, 50)   # June promo spike
        if day.month == 9 and day.day in range(5, 15):
            base_orders = rng.randint(5, 10)    # September dip

        for _ in range(base_orders):
            cust   = rng.choice(cust_ids)
            loc    = rng.choice(loc_list)
            status = rng.choice(statuses)
            rating = rng.choice([3,4,4,5,5,5]) if status == "completed" else None
            hour   = rng.choices(
                range(8, 23),
                weights=[1,2,5,8,6,3,2,7,9,5,3,2,2,2,1],
                k=1
            )[0]
            minute = rng.randint(0, 59)
            ts     = day.replace(hour=hour, minute=minute)

            # 1-4 items per order
            n_items = rng.randint(1, 4)
            chosen  = rng.sample(prod_rows, min(n_items, len(prod_rows)))
            total   = 0.0
            for pid, _, price in chosen:
                qty    = rng.randint(1, 3)
                line   = round(qty * price, 2)
                total += line
                item_rows.append((oid, pid, qty, price))

            total = round(total, 2)
            if status in ("cancelled", "refunded"):
                total = 0.0

            order_rows.append((oid, cust, loc, total, status, rating,
                               ts.strftime("%Y-%m-%d %H:%M:%S")))
            oid += 1

    c.executemany(
        "INSERT INTO orders (id, customer_id, location_id, total_amount, status, rating, ordered_at) "
        "VALUES (?,?,?,?,?,?,?)",
        order_rows,
    )
    c.executemany(
        "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?,?,?,?)",
        item_rows,
    )

    # ── Daily targets ────────────────────────────────────────
    for day_offset in range((end - start).days + 1):
        day = start + timedelta(days=day_offset)
        ds  = day.strftime("%Y-%m-%d")
        tgt = 5000 if day.weekday() < 5 else 7000
        c.execute("INSERT OR IGNORE INTO daily_targets (target_date, revenue_target, orders_target) VALUES (?,?,?)",
                  (ds, tgt, 80 if day.weekday() < 5 else 120))

    conn.commit()
    conn.close()

    total_orders = len(order_rows)
    print(f"✅ Database seeded: {DB_PATH}")
    print(f"   • {len(products)} products")
    print(f"   • 250 customers")
    print(f"   • {total_orders} orders")
    print(f"   • {len(item_rows)} order line items")


if __name__ == "__main__":
    seed()
