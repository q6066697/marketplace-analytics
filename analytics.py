from collections import defaultdict
from database import get_db

def fifo_allocations(db, start=None, end=None):
    """Allocate dated sales against dated receipt lots; deterministic by date then id."""
    products = db.execute("SELECT id,name FROM products ORDER BY id").fetchall()
    result = []
    for product in products:
        lots = [dict(x) for x in db.execute(
            "SELECT id,date,quantity,unit_cost FROM receipts WHERE product_id=? ORDER BY date,id",
            (product["id"],))]
        sales = db.execute("""SELECT s.*, m.name marketplace FROM sales s
            JOIN marketplaces m ON m.id=s.marketplace_id
            WHERE s.product_id=? AND (? IS NULL OR s.date>=?) AND (? IS NULL OR s.date<=?)
            ORDER BY s.date,s.id""", (product["id"],start,start,end,end)).fetchall()
        # FIFO balance must include all earlier sales to calculate correct period costs.
        all_sales = db.execute("SELECT * FROM sales WHERE product_id=? ORDER BY date,id",
                               (product["id"],)).fetchall()
        remaining = [lot["quantity"] for lot in lots]
        allocations = {}
        for sale in all_sales:
            need = sale["quantity"]; cost = 0.0; pieces=[]
            for i, lot in enumerate(lots):
                take = min(need, remaining[i])
                if take:
                    cost += take * lot["unit_cost"]
                    pieces.append({"receipt_date":lot["date"],"qty":take,"unit_cost":lot["unit_cost"]})
                    remaining[i] -= take; need -= take
                if not need: break
            if need:
                raise ValueError(f"Недостаточно товара {product['name']} на дату продажи {sale['date']}: дефицит {need} шт.")
            allocations[sale["id"]] = (cost, pieces)
        for sale in sales:
            cost, pieces = allocations[sale["id"]]
            result.append({"sale_id":sale["id"],"date":sale["date"],"marketplace":sale["marketplace"],
                "product":product["name"],"quantity":sale["quantity"],"revenue":sale["quantity"]*sale["unit_price"],
                "cogs":cost,"lots":pieces})
    return result

def build_report(start=None, end=None):
    db = get_db()
    try:
        receipts = db.execute("""SELECT r.*,p.name product FROM receipts r JOIN products p ON p.id=r.product_id
            WHERE (? IS NULL OR r.date>=?) AND (? IS NULL OR r.date<=?) ORDER BY r.date,r.id""",
            (start,start,end,end)).fetchall()
        sales = db.execute("""SELECT s.*,p.name product,m.name marketplace FROM sales s
            JOIN products p ON p.id=s.product_id JOIN marketplaces m ON m.id=s.marketplace_id
            WHERE (? IS NULL OR s.date>=?) AND (? IS NULL OR s.date<=?) ORDER BY s.date,s.id""",
            (start,start,end,end)).fetchall()
        expenses = db.execute("""SELECT e.*,p.name product,m.name marketplace FROM expenses e
            JOIN products p ON p.id=e.product_id JOIN marketplaces m ON m.id=e.marketplace_id
            WHERE (? IS NULL OR e.date>=?) AND (? IS NULL OR e.date<=?) ORDER BY e.date,e.id""",
            (start,start,end,end)).fetchall()
        fifo_rows = fifo_allocations(db, start, end)
        cogs_by_sale = {r["sale_id"]:r["cogs"] for r in fifo_rows}
        # Expense fixture is associated with the sales date/product/marketplace; production model uses sale_id.
        expense_total = sum(e["amount"] for e in expenses)
        revenue = sum(s["quantity"]*s["unit_price"] for s in sales)
        cogs = sum(cogs_by_sale[s["id"]] for s in sales)
        profit = revenue - cogs - expense_total
        # Inventory is current on-hand after all operations, not merely filtered-period movements.
        inventory=[]
        for p in db.execute("SELECT * FROM products ORDER BY id"):
            rec = db.execute("SELECT COALESCE(SUM(quantity),0) FROM receipts WHERE product_id=?",(p["id"],)).fetchone()[0]
            sold = db.execute("SELECT COALESCE(SUM(quantity),0) FROM sales WHERE product_id=?",(p["id"],)).fetchone()[0]
            returned = db.execute("SELECT COALESCE(SUM(quantity),0) FROM returns WHERE product_id=?",(p["id"],)).fetchone()[0]
            on_hand = rec - sold + returned
            # Remaining FIFO layers after all-time sales.
            allocations = fifo_allocations(db)
            consumed = defaultdict(int)
            for row in allocations:
                if row["product"] == p["name"]:
                    for lot in row["lots"]: consumed[lot["receipt_date"],lot["unit_cost"]] += lot["qty"]
            lots = db.execute("SELECT date,quantity,unit_cost FROM receipts WHERE product_id=? ORDER BY date,id",(p["id"],)).fetchall()
            qty_left=on_hand; value=0
            for lot in lots:
                used=consumed[lot["date"],lot["unit_cost"]]
                left=lot["quantity"]-used
                value += left*lot["unit_cost"]
            inventory.append({"product":p["name"],"quantity":on_hand,"value":value})
        by_product=defaultdict(lambda:{"revenue":0,"cogs":0,"expenses":0})
        by_market=defaultdict(lambda:{"revenue":0,"cogs":0,"expenses":0})
        for s in sales:
            rev=s["quantity"]*s["unit_price"]; cost=cogs_by_sale[s["id"]]
            by_product[s["product"]]["revenue"]+=rev; by_product[s["product"]]["cogs"]+=cost
            by_market[s["marketplace"]]["revenue"]+=rev; by_market[s["marketplace"]]["cogs"]+=cost
        for e in expenses:
            by_product[e["product"]]["expenses"]+=e["amount"]; by_market[e["marketplace"]]["expenses"]+=e["amount"]
        def finish(d):
            out=[]
            for name,v in d.items():
                v=dict(v); v["profit"]=v["revenue"]-v["cogs"]-v["expenses"]
                v["margin"]=v["profit"]/v["revenue"]*100 if v["revenue"] else 0
                out.append({"name":name,**v})
            return sorted(out,key=lambda x:x["name"])
        return {"receipts":receipts,"sales":sales,"expenses":expenses,"fifo":fifo_rows,
                "revenue":revenue,"cogs":cogs,"expenses_total":expense_total,"profit":profit,
                "margin":profit/revenue*100 if revenue else 0,"inventory":inventory,
                "inventory_value":sum(x["value"] for x in inventory),
                "by_product":finish(by_product),"by_market":finish(by_market)}
    finally:
        db.close()
