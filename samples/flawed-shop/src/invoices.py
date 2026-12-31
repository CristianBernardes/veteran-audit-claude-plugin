from database import connect


def invoice_total(order_id):
    items = connect().execute("SELECT * FROM items WHERE order_id = ?", (order_id,)).fetchall()
    total = 0
    for item in items:
        total += item["price"] * item["quantity"]
    if total >= 250:
        total = total * 0.9
    return total


def f(a, b, c):
    x = connect().execute("SELECT * FROM invoices WHERE number = ?", (a,)).fetchone()
    if x:
        if b:
            if c:
                return x["total"] - x["total"] * 0.05
            return x["total"]
    return None
