-- Creates the tables and sample data. Run once on an empty database.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE customers (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE products (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku           TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    category      TEXT NOT NULL,
    description   TEXT,
    price         NUMERIC(10,2) NOT NULL CHECK (price >= 0),
    stock_qty     INTEGER NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    is_returnable BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT NOT NULL REFERENCES customers(id),
    status       TEXT NOT NULL
                 CHECK (status IN ('paid', 'shipped', 'delivered', 'cancelled')),
    ordered_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ,
    CHECK (status <> 'delivered' OR delivered_at IS NOT NULL)
);
CREATE INDEX ON orders (customer_id);

CREATE TABLE order_items (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   BIGINT NOT NULL REFERENCES orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10,2) NOT NULL CHECK (unit_price >= 0),
    UNIQUE (order_id, product_id)
);

CREATE TABLE policy_documents (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title          TEXT NOT NULL,
    version        INTEGER NOT NULL DEFAULT 1,
    effective_from DATE NOT NULL,
    UNIQUE (title, version)
);

CREATE TABLE policy_chunks (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id BIGINT NOT NULL REFERENCES policy_documents(id),
    chunk_index INTEGER NOT NULL,
    content     TEXT NOT NULL,
    embedding   VECTOR(1024),
    UNIQUE (document_id, chunk_index)
);

CREATE TABLE return_requests (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_item_id   BIGINT NOT NULL REFERENCES order_items(id),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    reason          TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'requested'
                    CHECK (status IN ('requested', 'approved', 'rejected')),
    agent_note      TEXT,
    policy_chunk_id BIGINT REFERENCES policy_chunks(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at      TIMESTAMPTZ,
    decided_by      TEXT
);
CREATE UNIQUE INDEX one_open_return_per_item
    ON return_requests (order_item_id) WHERE status = 'requested';

INSERT INTO customers (name, email)
SELECT 'Customer ' || g, 'customer' || g || '@example.com'
FROM generate_series(1, 100) g;

INSERT INTO products (sku, name, category, price, stock_qty, is_returnable)
SELECT 'SKU-' || lpad(g::text, 3, '0'),
       (ARRAY['Running Shoes','T-Shirt','Backpack','Water Bottle','Socks','Hoodie'])[(g-1)%6+1] || ' ' || g,
       (ARRAY['Shoes','Clothing','Bags','Accessories','Underwear','Clothing'])[(g-1)%6+1],
       10 + g * 3,
       (g * 7) % 40,
       (g-1)%6+1 <> 5
FROM generate_series(1, 30) g;

INSERT INTO orders (customer_id, status, ordered_at, delivered_at)
SELECT c.id, s.status,
       now() - make_interval(days => s.age),
       CASE WHEN s.status = 'delivered'
            THEN now() - make_interval(days => s.age - 2) END
FROM (
    SELECT g, (g-1)%100+1 AS cust, 3 + g%40 AS age,
           CASE g%10 WHEN 0 THEN 'cancelled' WHEN 1 THEN 'shipped'
                     WHEN 2 THEN 'paid' ELSE 'delivered' END AS status
    FROM generate_series(1, 300) g
) s
JOIN customers c ON c.email = 'customer' || s.cust || '@example.com'
ORDER BY s.g;

INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT o.id, p.id, o.id % 3 + 1, p.price
FROM orders o
JOIN products p ON p.sku = 'SKU-' || lpad((o.id % 30 + 1)::text, 3, '0');

WITH doc AS (
    INSERT INTO policy_documents (title, effective_from)
    VALUES ('Return Policy', DATE '2026-01-01')
    RETURNING id
)
INSERT INTO policy_chunks (document_id, chunk_index, content)
SELECT doc.id, v.chunk_index, v.content
FROM doc, (VALUES
    (1, 'Return window: items can be returned within 14 days after delivery.'),
    (2, 'Non-returnable items: socks and underwear cannot be returned for hygiene reasons.'),
    (3, 'Condition: returned items must be unused and in their original packaging.'),
    (4, 'Approval: every return request is reviewed by the shop owner before a refund is issued.'),
    (5, 'Orders not yet delivered cannot be returned. Contact the shop to ask about cancellation.'),
    (6, 'Damaged or wrong items: report them within 14 days after delivery. The shop pays return shipping.')
) AS v(chunk_index, content);