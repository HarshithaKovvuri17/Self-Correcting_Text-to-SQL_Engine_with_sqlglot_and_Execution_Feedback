import random
import datetime
import os

random.seed(42)

regions = ['North America', 'Europe', 'Asia-Pacific', 'Latin America', 'Middle East', None]
first_names = [
    'Alice', 'Bob', 'Charlie', 'Diana', 'Evan', 'Fiona', 'George', 'Hannah',
    'Ian', 'Julia', 'Kevin', 'Laura', 'Michael', 'Nina', 'Oscar', 'Paula',
    'Quinn', 'Rachel', 'Sam', 'Tina', 'Uma', 'Victor', 'Wendy', 'Xavier', 'Yara', 'Zack'
]
last_names = [
    'Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis',
    'Rodriguez', 'Martinez', 'Hernandez', 'Lopez', 'Gonzalez', 'Wilson', 'Anderson',
    'Thomas', 'Taylor', 'Moore', 'Jackson', 'Martin'
]

products = [
    ('Laptop Pro 15', 1299.99),
    ('Wireless Noise-Canceling Headphones', 199.99),
    ('Mechanical Keyboard', 89.50),
    ('Ergonomic Mouse', 49.99),
    ('4K Ultra HD Monitor', 349.99),
    ('USB-C Docking Station', 119.50),
    ('Webcam HD 1080p', 69.99),
    ('Portable SSD 1TB', 99.99),
    ('Desk Mat XL', 24.99),
    ('Aluminum Laptop Stand', 39.99),
    ('Smart Speaker', 79.99),
    ('Wireless Charging Pad', 29.99)
]

statuses = ['completed', 'completed', 'completed', 'processing', 'cancelled']

lines = []
lines.append('-- ==============================================================================')
lines.append('-- Seed Script for Self-Correcting Text-to-SQL Engine')
lines.append('-- Messy Schema Intentional Traps:')
lines.append('-- 1. customers PK is customer_id (not id)')
lines.append('-- 2. orders FK is cust_id (mismatch with customer_id)')
lines.append('-- 3. customers.region allows NULL values')
lines.append('-- 4. orders.total_amount is denormalized, while line_items has qty and unit_price')
lines.append('-- ==============================================================================')
lines.append('')
lines.append('DROP TABLE IF EXISTS line_items CASCADE;')
lines.append('DROP TABLE IF EXISTS orders CASCADE;')
lines.append('DROP TABLE IF EXISTS customers CASCADE;')
lines.append('')
lines.append('CREATE TABLE customers (')
lines.append('    customer_id SERIAL PRIMARY KEY,')
lines.append('    name VARCHAR(100) NOT NULL,')
lines.append('    region VARCHAR(50) NULL')
lines.append(');')
lines.append('')
lines.append('CREATE TABLE orders (')
lines.append('    id SERIAL PRIMARY KEY,')
lines.append('    cust_id INTEGER NOT NULL REFERENCES customers(customer_id),')
lines.append('    order_date DATE NOT NULL,')
lines.append('    total_amount NUMERIC(10, 2) NOT NULL,')
lines.append('    status VARCHAR(20) DEFAULT \'completed\'')
lines.append(');')
lines.append('')
lines.append('CREATE TABLE line_items (')
