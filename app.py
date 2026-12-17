from flask import Flask, render_template, request, redirect, url_for, flash
from database import get_db, init_db, seed_db
from analytics import build_report, fifo_allocations

app = Flask(__name__)
app.secret_key = "local-prototype-key"

@app.before_request
def setup():
    init_db()
    seed_db()

@app.route("/")
def dashboard():
    start = request.args.get("start", "")
    end = request.args.get("end", "")
    report = build_report(start or None, end or None)
    return render_template("dashboard.html", report=report, start=start, end=end)

@app.route("/operations")
def operations():
    db = get_db()
    receipts = db.execute("""SELECT r.*, p.name product FROM receipts r JOIN products p ON p.id=r.product_id ORDER BY r.date, r.id""").fetchall()
    sales = db.execute("""SELECT s.*, p.name product, m.name marketplace FROM sales s JOIN products p ON p.id=s.product_id JOIN marketplaces m ON m.id=s.marketplace_id ORDER BY s.date, s.id""").fetchall()
    expenses = db.execute("""SELECT e.*, p.name product, m.name marketplace FROM expenses e JOIN products p ON p.id=e.product_id JOIN marketplaces m ON m.id=e.marketplace_id ORDER BY e.id""").fetchall()
    return render_template("operations.html", receipts=receipts, sales=sales, expenses=expenses)

@app.route("/add", methods=["POST"])
def add_operation():
    kind = request.form.get("kind")
    db = get_db()
    try:
        if kind == "receipt":
            product_id = int(request.form["product_id"])
            qty = int(request.form["quantity"])
            cost = float(request.form["unit_cost"])
            if qty <= 0 or cost < 0: raise ValueError("Количество должно быть > 0, цена — неотрицательной.")
            db.execute("INSERT INTO receipts(date, product_id, quantity, unit_cost, source) VALUES(?,?,?,?,?)",
                       (request.form["date"], product_id, qty, cost, "manual"))
        elif kind == "sale":
            product_id = int(request.form["product_id"])
            qty = int(request.form["quantity"])
            price = float(request.form["unit_price"])
            if qty <= 0 or price < 0: raise ValueError("Количество должно быть > 0, цена — неотрицательной.")
            db.execute("INSERT INTO sales(date, marketplace_id, product_id, quantity, unit_price, external_id, source) VALUES(?,?,?,?,?,?,?)",
                       (request.form["date"], int(request.form["marketplace_id"]), product_id, qty, price, None, "manual"))
        else:
            raise ValueError("Неизвестный тип операции.")
        db.commit()
        flash("Операция добавлена. Показатели пересчитаны.", "success")
    except (ValueError, KeyError) as exc:
        db.rollback()
        flash(str(exc), "error")
    return redirect(url_for("operations"))

@app.route("/fifo")
def fifo():
    db = get_db()
    rows = fifo_allocations(db)
    return render_template("fifo.html", rows=rows)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
