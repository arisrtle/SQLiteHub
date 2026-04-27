from __future__ import annotations

import sqlite3
from pathlib import Path


EMPLOYEE_ROWS = [
    ("Alice", "Engineering", 24000, "2021-03-15"),
    ("Bob", "Engineering", 22000, "2020-08-01"),
    ("Carol", "Finance", 21000, "2019-11-20"),
    ("David", "Finance", 18000, "2022-02-10"),
    ("Eve", "HR", 16000, "2021-06-18"),
    ("Frank", "HR", 15500, "2023-01-05"),
    ("Grace", "Sales", 23000, "2020-04-09"),
    ("Heidi", "Sales", 20500, "2022-09-12"),
    ("Ivan", "Operations", 17500, "2018-12-01"),
    ("Judy", "Operations", 18500, "2021-10-25"),
]

ORDER_ROWS = [
    ("Smart Sensor", "Device", "2026-03-29 09:15:00", 6, "Grace", 1280.0, 7680.0, "Hangzhou MedTech", "East"),
    ("Edge Gateway", "Device", "2026-03-30 14:20:00", 3, "Heidi", 4200.0, 12600.0, "Suzhou Factory", "East"),
    ("Cloud Monitor", "Software", "2026-03-31 10:05:00", 12, "Grace", 860.0, 10320.0, "Nanjing Labs", "East"),
    ("Service Plan", "Service", "2026-04-01 16:40:00", 5, "Bob", 1500.0, 7500.0, "Wuhan Clinic", "Central"),
    ("AI Camera", "Device", "2026-04-02 11:30:00", 4, "Alice", 2600.0, 10400.0, "Chengdu Retail", "West"),
    ("Smart Sensor", "Device", "2026-04-03 13:10:00", 9, "Grace", 1280.0, 11520.0, "Qingdao Port", "North"),
    ("Cloud Monitor", "Software", "2026-04-04 09:50:00", 8, "Heidi", 860.0, 6880.0, "Beijing Health", "North"),
    ("Service Plan", "Service", "2026-04-05 15:25:00", 7, "Carol", 1500.0, 10500.0, "Shenzhen Bio", "South"),
    ("AI Camera", "Device", "2026-04-07 10:00:00", 5, "Grace", 2600.0, 13000.0, "Xiamen Security", "South"),
    ("Edge Gateway", "Device", "2026-04-08 17:05:00", 2, "Heidi", 4200.0, 8400.0, "Tianjin Energy", "North"),
    ("Smart Sensor", "Device", "2026-04-10 08:45:00", 10, "Alice", 1280.0, 12800.0, "Shanghai Auto", "East"),
    ("Service Plan", "Service", "2026-04-11 14:55:00", 6, "Bob", 1500.0, 9000.0, "Zhengzhou Foods", "Central"),
    ("Cloud Monitor", "Software", "2026-04-13 11:20:00", 14, "Grace", 860.0, 12040.0, "Ningbo Logistics", "East"),
    ("AI Camera", "Device", "2026-04-15 16:10:00", 3, "Carol", 2600.0, 7800.0, "Kunming Transit", "West"),
    ("Edge Gateway", "Device", "2026-04-17 09:35:00", 4, "Heidi", 4200.0, 16800.0, "Jinan Steel", "North"),
    ("Smart Sensor", "Device", "2026-04-18 13:45:00", 7, "Bob", 1280.0, 8960.0, "Foshan HomeTech", "South"),
    ("Cloud Monitor", "Software", "2026-04-20 10:30:00", 9, "Alice", 860.0, 7740.0, "Hefei Research", "East"),
    ("Service Plan", "Service", "2026-04-22 15:00:00", 4, "Grace", 1500.0, 6000.0, "Changsha Pharma", "Central"),
    ("AI Camera", "Device", "2026-04-24 12:40:00", 6, "Heidi", 2600.0, 15600.0, "Harbin Metro", "North"),
    ("Edge Gateway", "Device", "2026-04-26 18:15:00", 3, "Alice", 4200.0, 12600.0, "Guiyang Mining", "West"),
]


def seed_database(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("DROP TABLE IF EXISTS orders")
    conn.execute("DROP TABLE IF EXISTS employees")
    conn.execute(
        """
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            salary REAL NOT NULL,
            hire_date TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            sold_at TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            sold_by TEXT NOT NULL,
            unit_price REAL NOT NULL,
            total_amount REAL NOT NULL,
            customer_name TEXT NOT NULL,
            region TEXT NOT NULL
        )
        """
    )
    conn.executemany(
        "INSERT INTO employees (name, department, salary, hire_date) VALUES (?, ?, ?, ?)",
        EMPLOYEE_ROWS,
    )
    conn.executemany(
        """
        INSERT INTO orders (
            product_name, category, sold_at, quantity, sold_by,
            unit_price, total_amount, customer_name, region
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ORDER_ROWS,
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    seed_database(Path(__file__).resolve().parent / "sample.db")
