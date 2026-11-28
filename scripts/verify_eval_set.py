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
