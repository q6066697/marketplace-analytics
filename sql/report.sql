-- Основной запрос отчёта продаж, выручки и расходов по товару/площадке.
-- В приложении FIFO-себестоимость рассчитывается отдельным детерминированным проходом.
SELECT
    p.name AS product,
    m.name AS marketplace,
    SUM(s.quantity) AS units_sold,
    SUM(s.quantity * s.unit_price) AS revenue,
    COALESCE(SUM(e.amount), 0) AS marketplace_expenses
FROM sales s
JOIN products p ON p.id = s.product_id
JOIN marketplaces m ON m.id = s.marketplace_id
LEFT JOIN expenses e
  ON e.product_id = s.product_id
 AND e.marketplace_id = s.marketplace_id
 AND e.date = s.date
WHERE (:date_from IS NULL OR s.date >= :date_from)
  AND (:date_to IS NULL OR s.date <= :date_to)
GROUP BY p.id, m.id
ORDER BY p.name, m.name;
