-- Line-level sales with dimensions attached.
-- LEFT JOINs on purpose: we want orphaned keys to come through so the
-- quality checks can count them, not silently disappear.
SELECT
    f.order_id,
    f.order_line,
    DATE(f.order_date)                                   AS order_date,
    f.customer_key,
    c.customer_id,
    c.segment,
    c.region,
    DATE(c.signup_date)                                  AS signup_date,
    f.product_key,
    p.sku,
    p.category,
    f.channel,
    f.quantity,
    f.unit_price,
    f.discount_pct,
    p.unit_cost,
    ROUND(f.quantity * f.unit_price * (1 - f.discount_pct), 2) AS net_sales,
    ROUND(f.quantity * p.unit_cost, 2)                   AS cogs
FROM fact_sales f
LEFT JOIN dim_customer c ON c.customer_key = f.customer_key
LEFT JOIN dim_product  p ON p.product_key  = f.product_key
