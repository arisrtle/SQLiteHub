---
name: sqlite-sample
description: Query the sample SQLite database with employees and orders. Use when the user asks about employees, salary ranking, product sales, recent orders, or sales performance.
---

# SQLite Sample Skill

This skill handles read-only SQL queries against `data/sample.db`.

## Schema

Read `skills/sqlite-sample/references/schema.md` before writing SQL.

## How to use

1. First decide which table matches the question:
   - `employees`: employee info, department, salary, hire date
   - `orders`: product sales, recent deals, quantity, revenue, sales performance
2. Translate the user's question into a `SELECT` query.
3. Run:

       bash: python skills/sqlite-sample/scripts/query.py --sql "SELECT ..."

4. Summarize the JSON result for the user.

## Routing Hints

- "Top 3 employees by salary" -> query `employees`
- "Best-selling product" -> query `orders`
- "Top performing employee" -> query `orders`, aggregate by `sold_by`, and return both the employee name and a short performance summary

## Safety

- Only `SELECT` is allowed.
- If the query has no `LIMIT`, the script will append `LIMIT 100`.

## Examples

- Highest paid employees:

       SELECT name, department, salary FROM employees ORDER BY salary DESC LIMIT 3

- Best-selling product by quantity:

       SELECT product_name, SUM(quantity) AS total_quantity
       FROM orders
       GROUP BY product_name
       ORDER BY total_quantity DESC
       LIMIT 1

- Best sales performer by revenue:

       SELECT sold_by, SUM(total_amount) AS total_sales, SUM(quantity) AS total_units, COUNT(*) AS order_count
       FROM orders
       GROUP BY sold_by
       ORDER BY total_sales DESC
       LIMIT 1

- Top 5 employees by years of service:

       SELECT name, department, 
              strftime('%Y', 'now') - strftime('%Y', hire_date) AS years_of_service
       FROM employees
       ORDER BY years_of_service DESC
       LIMIT 5
