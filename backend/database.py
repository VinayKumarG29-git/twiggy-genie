
import sqlite3
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "twiggy.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS restaurants (
            id TEXT PRIMARY KEY,
            data TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS dishes (
            id TEXT PRIMARY KEY,
            data TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def seed_database():
    conn = get_connection()

    for table in ["restaurants", "dishes"]:
        with open(DATA_DIR / f"{table}.json",
                  encoding="utf-8") as file:
            records = json.load(file)

        for record in records:
            record_id = record.get("id")

            if record_id is None:
                key = "restaurant_id" if table == "restaurants" else "dish_id"
                record_id = record[key]

            conn.execute(
                f"INSERT OR REPLACE INTO {table} (id, data) VALUES (?, ?)",
                (str(record_id), json.dumps(record))
            )

    conn.commit()
    conn.close()


def get_restaurants():
    conn = get_connection()
    rows = conn.execute("SELECT data FROM restaurants").fetchall()
    conn.close()
    return [json.loads(row["data"]) for row in rows]


def get_dishes():
    conn = get_connection()
    rows = conn.execute("SELECT data FROM dishes").fetchall()
    conn.close()
    return [json.loads(row["data"]) for row in rows]


def initialize_users():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            address TEXT NOT NULL,
            city TEXT NOT NULL,
            diet TEXT NOT NULL,
            allergens TEXT NOT NULL,
            budget REAL NOT NULL
        )
    """)

    conn.commit()
    conn.close()
