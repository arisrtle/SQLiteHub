# employees

- `id`: INTEGER PRIMARY KEY
- `name`: TEXT
- `department`: TEXT
- `salary`: REAL
- `hire_date`: TEXT (`YYYY-MM-DD`)

# orders

- `id`: INTEGER PRIMARY KEY
- `product_name`: TEXT
- `category`: TEXT
- `sold_at`: TEXT (`YYYY-MM-DD HH:MM:SS`)
- `quantity`: INTEGER
- `sold_by`: TEXT
- `unit_price`: REAL
- `total_amount`: REAL
- `customer_name`: TEXT
- `region`: TEXT

# Table Selection Guide

- Questions about employee info, department, salary ranking, or hire date: query `employees`
- Questions about product sales, order counts, revenue, recent deals, or sales performance: query `orders`
- Questions like "Top performing employee": aggregate `orders` by `sold_by`, and return the employee name with summarized performance

# Example Queries

```sql
SELECT name, department, salary
FROM employees
ORDER BY salary DESC
LIMIT 3
```

```sql
SELECT product_name, SUM(quantity) AS total_quantity
FROM orders
GROUP BY product_name
ORDER BY total_quantity DESC
LIMIT 1
```

```sql
SELECT sold_by, SUM(total_amount) AS total_sales, SUM(quantity) AS total_units, COUNT(*) AS order_count
FROM orders
GROUP BY sold_by
ORDER BY total_sales DESC
LIMIT 1
```
