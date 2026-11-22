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
lines.append('    id SERIAL PRIMARY KEY,')
lines.append('    order_id INTEGER NOT NULL REFERENCES orders(id),')
lines.append('    product_name VARCHAR(100) NOT NULL,')
lines.append('    qty INTEGER NOT NULL,')
lines.append('    unit_price NUMERIC(10, 2) NOT NULL')
lines.append(');')
lines.append('')

# Generate 120 customers (>= 100 required)
lines.append('-- -----------------------------------------------------------------------------')
lines.append('-- 1. Seed Customers (120 rows >= 100)')
lines.append('-- -----------------------------------------------------------------------------')
customer_inserts = []
for i in range(1, 121):
    fname = random.choice(first_names)
    lname = random.choice(last_names)
    name = f"{fname} {lname}"
    reg = random.choice(regions)
    reg_val = f"'{reg}'" if reg else "NULL"
    customer_inserts.append(f"({i}, '{name}', {reg_val})")

lines.append("INSERT INTO customers (customer_id, name, region) VALUES\n" + ",\n".join(customer_inserts) + ";")
lines.append("")

# Generate 600 orders (>= 500 required) and ~1800 line items (>= 1500 required)
lines.append('-- -----------------------------------------------------------------------------')
lines.append('-- 2. Seed Orders (600 rows >= 500) and Line Items (~1800 rows >= 1500)')
lines.append('-- -----------------------------------------------------------------------------')

order_inserts = []
line_item_inserts = []
line_item_id = 1

base_date = datetime.date(2023, 1, 1)

for order_id in range(1, 601):
    cust_id = random.randint(1, 120)
    day_offset = random.randint(0, 700)
    order_date = base_date + datetime.timedelta(days=day_offset)
    status = random.choice(statuses)
    
    # 2 to 4 line items per order
    num_items = random.randint(2, 4)
    order_total = 0.0
    for _ in range(num_items):
        prod, price = random.choice(products)
        qty = random.randint(1, 3)
        item_total = round(qty * price, 2)
        order_total += item_total
        line_item_inserts.append(f"({line_item_id}, {order_id}, '{prod}', {qty}, {price:.2f})")
        line_item_id += 1
    
    order_total = round(order_total, 2)
    order_inserts.append(f"({order_id}, {cust_id}, '{order_date}', {order_total:.2f}, '{status}')")

lines.append("INSERT INTO orders (id, cust_id, order_date, total_amount, status) VALUES\n" + ",\n".join(order_inserts) + ";")
lines.append("")
lines.append("INSERT INTO line_items (id, order_id, product_name, qty, unit_price) VALUES\n" + ",\n".join(line_item_inserts) + ";")
lines.append("")

# PostgreSQL sequence reset
lines.append("DO $$")
lines.append("BEGIN")
lines.append("    IF EXISTS (SELECT 1 FROM pg_class WHERE relname = 'customers_customer_id_seq') THEN")
lines.append("        PERFORM setval('customers_customer_id_seq', (SELECT MAX(customer_id) FROM customers));")
lines.append("    END IF;")
lines.append("    IF EXISTS (SELECT 1 FROM pg_class WHERE relname = 'orders_id_seq') THEN")
lines.append("        PERFORM setval('orders_id_seq', (SELECT MAX(id) FROM orders));")
lines.append("    END IF;")
lines.append("    IF EXISTS (SELECT 1 FROM pg_class WHERE relname = 'line_items_id_seq') THEN")
lines.append("        PERFORM setval('line_items_id_seq', (SELECT MAX(id) FROM line_items));")
lines.append("    END IF;")
lines.append("END $$;")

os.makedirs('scripts', exist_ok=True)
with open('scripts/seed_db.sql', 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))

print(f"Successfully generated scripts/seed_db.sql with 120 customers, 600 orders, and {line_item_id - 1} line items.")
