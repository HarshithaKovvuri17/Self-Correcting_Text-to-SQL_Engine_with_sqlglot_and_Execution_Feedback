"""Validation and creation script for data/eval_set.json."""

import json
import os
import sys

sys.path.insert(0, os.path.abspath("."))
from src.db import db_manager

eval_data = [
    {
        "id": 1,
        "question": "List the names of all customers located in the 'North America' region.",
        "difficulty": "easy",
        "gold_sql": "SELECT name FROM customers WHERE region = 'North America';"
    },
    {
        "id": 2,
        "question": "How many total customers do we have in our database?",
        "difficulty": "easy",
        "gold_sql": "SELECT COUNT(*) AS total_customers FROM customers;"
    },
    {
        "id": 3,
        "question": "Find all customers whose region is unknown or not specified.",
        "difficulty": "easy",
        "gold_sql": "SELECT customer_id, name FROM customers WHERE region IS NULL;"
    },
    {
        "id": 4,
        "question": "What is the total revenue across all completed orders?",
        "difficulty": "easy",
        "gold_sql": "SELECT SUM(total_amount) AS total_revenue FROM orders WHERE status = 'completed';"
    },
    {
        "id": 5,
        "question": "List the order IDs and order dates for all cancelled orders.",
        "difficulty": "easy",
        "gold_sql": "SELECT id, order_date FROM orders WHERE status = 'cancelled';"
    },
    {
        "id": 6,
        "question": "How many orders were placed in the year 2023?",
        "difficulty": "easy",
        "gold_sql": "SELECT COUNT(*) AS order_count FROM orders WHERE order_date >= '2023-01-01' AND order_date <= '2023-12-31';"
    },
    {
        "id": 7,
        "question": "What is the average order total amount for completed orders?",
        "difficulty": "easy",
        "gold_sql": "SELECT AVG(total_amount) AS avg_total FROM orders WHERE status = 'completed';"
    },
    {
        "id": 8,
        "question": "List all distinct regions where we have customers.",
        "difficulty": "easy",
        "gold_sql": "SELECT DISTINCT region FROM customers WHERE region IS NOT NULL;"
    },
    {
        "id": 9,
        "question": "Show the top 5 most expensive products by unit price in line items.",
        "difficulty": "easy",
        "gold_sql": "SELECT DISTINCT product_name, unit_price FROM line_items ORDER BY unit_price DESC LIMIT 5;"
    },
    {
        "id": 10,
        "question": "Find the total number of items ordered across all line items.",
        "difficulty": "easy",
        "gold_sql": "SELECT SUM(qty) AS total_items FROM line_items;"
    },
    {
        "id": 11,
        "question": "Which customers have placed at least one order? Return their customer IDs and names.",
        "difficulty": "medium",
        "gold_sql": "SELECT DISTINCT c.customer_id, c.name FROM customers c JOIN orders o ON c.customer_id = o.cust_id;"
    },
    {
        "id": 12,
        "question": "Find the top 5 customers by total spending on completed orders.",
        "difficulty": "medium",
        "gold_sql": "SELECT c.customer_id, c.name, SUM(o.total_amount) AS total_spent FROM customers c JOIN orders o ON c.customer_id = o.cust_id WHERE o.status = 'completed' GROUP BY c.customer_id, c.name ORDER BY total_spent DESC LIMIT 5;"
    },
    {
        "id": 13,
        "question": "List the customer names and order counts for customers with more than 5 orders.",
        "difficulty": "medium",
        "gold_sql": "SELECT c.name, COUNT(o.id) AS order_count FROM customers c JOIN orders o ON c.customer_id = o.cust_id GROUP BY c.customer_id, c.name HAVING COUNT(o.id) > 5;"
    },
    {
        "id": 14,
        "question": "Calculate the total revenue generated from each region.",
        "difficulty": "medium",
        "gold_sql": "SELECT c.region, SUM(o.total_amount) AS region_revenue FROM customers c JOIN orders o ON c.customer_id = o.cust_id WHERE o.status = 'completed' AND c.region IS NOT NULL GROUP BY c.region;"
    },
    {
        "id": 15,
        "question": "Which 5 products have the highest total quantity sold across all line items?",
        "difficulty": "medium",
        "gold_sql": "SELECT product_name, SUM(qty) AS total_qty FROM line_items GROUP BY product_name ORDER BY total_qty DESC LIMIT 5;"
    },
    {
        "id": 16,
        "question": "Find all customers who have never placed an order.",
        "difficulty": "medium",
        "gold_sql": "SELECT c.customer_id, c.name FROM customers c LEFT JOIN orders o ON c.customer_id = o.cust_id WHERE o.id IS NULL;"
    },
    {
        "id": 17,
        "question": "What is the monthly breakdown of order counts and total revenue for 2023?",
        "difficulty": "medium",
        "gold_sql": "SELECT strftime('%Y-%m', order_date) AS order_month, COUNT(id) AS order_count, SUM(total_amount) AS monthly_revenue FROM orders WHERE order_date >= '2023-01-01' AND order_date <= '2023-12-31' GROUP BY order_month ORDER BY order_month;"
    },
    {
        "id": 18,
        "question": "List the names of customers who purchased 'Laptop Pro 15'.",
        "difficulty": "medium",
        "gold_sql": "SELECT DISTINCT c.name FROM customers c JOIN orders o ON c.customer_id = o.cust_id JOIN line_items li ON o.id = li.order_id WHERE li.product_name = 'Laptop Pro 15';"
    },
    {
        "id": 19,
        "question": "Find the total quantity of 'Mechanical Keyboard' ordered in 2023.",
        "difficulty": "medium",
        "gold_sql": "SELECT SUM(li.qty) AS total_keyboards FROM line_items li JOIN orders o ON li.order_id = o.id WHERE li.product_name = 'Mechanical Keyboard' AND o.order_date >= '2023-01-01' AND o.order_date <= '2023-12-31';"
    },
    {
        "id": 20,
        "question": "Which region has the highest average customer spending on completed orders?",
        "difficulty": "medium",
        "gold_sql": "SELECT c.region, AVG(o.total_amount) AS avg_spending FROM customers c JOIN orders o ON c.customer_id = o.cust_id WHERE o.status = 'completed' AND c.region IS NOT NULL GROUP BY c.region ORDER BY avg_spending DESC LIMIT 1;"
    },
    {
        "id": 21,
        "question": "Find the top 3 customers in the 'Europe' region by total expenditure.",
        "difficulty": "hard",
        "gold_sql": "SELECT c.customer_id, c.name, SUM(o.total_amount) AS total_spent FROM customers c JOIN orders o ON c.customer_id = o.cust_id WHERE c.region = 'Europe' AND o.status = 'completed' GROUP BY c.customer_id, c.name ORDER BY total_spent DESC LIMIT 3;"
    },
    {
        "id": 22,
        "question": "Identify the products that generated more than $10,000 in total sales revenue.",
        "difficulty": "hard",
        "gold_sql": "SELECT product_name, SUM(qty * unit_price) AS product_revenue FROM line_items GROUP BY product_name HAVING SUM(qty * unit_price) > 10000 ORDER BY product_revenue DESC;"
    },
    {
        "id": 23,
        "question": "List all orders where the order total does not equal the calculated sum of its line items.",
        "difficulty": "hard",
        "gold_sql": "SELECT o.id, o.total_amount, ROUND(SUM(li.qty * li.unit_price), 2) AS calculated_amount FROM orders o JOIN line_items li ON o.id = li.order_id GROUP BY o.id, o.total_amount HAVING ROUND(ABS(o.total_amount - SUM(li.qty * li.unit_price)), 2) > 0.05;"
    },
    {
        "id": 24,
        "question": "Which customer placed the single largest order by total amount, and what was the amount?",
        "difficulty": "hard",
        "gold_sql": "SELECT c.customer_id, c.name, o.id AS order_id, o.total_amount FROM customers c JOIN orders o ON c.customer_id = o.cust_id ORDER BY o.total_amount DESC LIMIT 1;"
    },
    {
        "id": 25,
        "question": "Find the customer who purchased the highest variety (distinct product count) of products.",
        "difficulty": "hard",
        "gold_sql": "SELECT c.customer_id, c.name, COUNT(DISTINCT li.product_name) AS unique_products FROM customers c JOIN orders o ON c.customer_id = o.cust_id JOIN line_items li ON o.id = li.order_id GROUP BY c.customer_id, c.name ORDER BY unique_products DESC LIMIT 1;"
    },
    {
        "id": 26,
        "question": "For each customer in 'Asia-Pacific', show their total number of orders and their most recent order date.",
        "difficulty": "hard",
        "gold_sql": "SELECT c.customer_id, c.name, COUNT(o.id) AS total_orders, MAX(o.order_date) AS latest_order_date FROM customers c JOIN orders o ON c.customer_id = o.cust_id WHERE c.region = 'Asia-Pacific' GROUP BY c.customer_id, c.name;"
    },
    {
        "id": 27,
        "question": "Calculate the percentage of total company revenue contributed by each product.",
        "difficulty": "hard",
        "gold_sql": "SELECT product_name, ROUND(SUM(qty * unit_price) * 100.0 / (SELECT SUM(qty * unit_price) FROM line_items), 2) AS revenue_pct FROM line_items GROUP BY product_name ORDER BY revenue_pct DESC;"
    },
    {
        "id": 28,
        "question": "Find all customers who have ordered both 'Laptop Pro 15' and 'Wireless Noise-Canceling Headphones'.",
        "difficulty": "hard",
        "gold_sql": "SELECT c.customer_id, c.name FROM customers c JOIN orders o ON c.customer_id = o.cust_id JOIN line_items li ON o.id = li.order_id WHERE li.product_name = 'Laptop Pro 15' INTERSECT SELECT c.customer_id, c.name FROM customers c JOIN orders o ON c.customer_id = o.cust_id JOIN line_items li ON o.id = li.order_id WHERE li.product_name = 'Wireless Noise-Canceling Headphones';"
    },
    {
        "id": 29,
        "question": "List the top 3 customers who have the most cancelled orders.",
        "difficulty": "hard",
        "gold_sql": "SELECT c.customer_id, c.name, COUNT(o.id) AS cancelled_orders FROM customers c JOIN orders o ON c.customer_id = o.cust_id WHERE o.status = 'cancelled' GROUP BY c.customer_id, c.name ORDER BY cancelled_orders DESC LIMIT 3;"
    },
    {
        "id": 30,
        "question": "Find customers whose total spending exceeds the average spending of all customers who placed orders.",
        "difficulty": "hard",
        "gold_sql": "WITH customer_spend AS (SELECT cust_id, SUM(total_amount) AS total_spent FROM orders WHERE status = 'completed' GROUP BY cust_id) SELECT c.customer_id, c.name, cs.total_spent FROM customers c JOIN customer_spend cs ON c.customer_id = cs.cust_id WHERE cs.total_spent > (SELECT AVG(total_spent) FROM customer_spend) ORDER BY cs.total_spent DESC;"
    }
]

# Verify all queries against db
db_manager.seed_if_needed()
print(f"Testing {len(eval_data)} gold SQL queries against DB...")

all_valid = True
for item in eval_data:
    res = db_manager.execute_query(item["gold_sql"])
    if not res["success"]:
        print(f"FAILED query id {item['id']}: {res['error']}")
        print(f"SQL: {item['gold_sql']}")
        all_valid = False
    else:
        # print(f"Query {item['id']} OK: {res['row_count']} rows returned")
        pass

if all_valid:
    print("ALL 30 gold SQL queries executed successfully!")
    os.makedirs("data", exist_ok=True)
    with open("data/eval_set.json", "w", encoding="utf-8") as f:
        json.dump(eval_data, f, indent=2)
    print("Saved to data/eval_set.json")
else:
    print("Some queries failed, check output above.")
