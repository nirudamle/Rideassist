"""Role-scoped, read-only view of ridewise.db. The model only ever queries this copy."""
import re, sqlite3, time

TABLES = ["customers", "vehicles", "bookings", "payments", "damage_reports"]

def scoped_db(path, role, customer_id=None):
    if role not in ("customer", "agent"):
        raise ValueError("unknown role")
    mem = sqlite3.connect("file::memory:", uri=True, check_same_thread=False)
    mem.execute("ATTACH DATABASE ? AS src", (f"file:{path}?mode=ro",))
    for t in TABLES:
        mem.execute(f"CREATE TABLE {t} AS SELECT * FROM src.{t} WHERE 0")

    if role == "agent":
        for t in TABLES:
            mem.execute(f"INSERT INTO {t} SELECT * FROM src.{t}")
        mem.execute("""UPDATE customers SET phone='******'||substr(phone,-4), email='***',
                       driving_license_no='***', date_of_birth='***'""")
        # free text can carry phone numbers
        for rowid, text in mem.execute("SELECT rowid, remarks FROM payments").fetchall():
            if text:
                mem.execute("UPDATE payments SET remarks=? WHERE rowid=?",
                            (re.sub(r"\d{10}", "[phone]", text), rowid))
    else:
        cid = (customer_id or "").strip().upper()
        mine = "SELECT booking_id FROM src.bookings WHERE customer_id=?"
        mem.execute("INSERT INTO customers SELECT * FROM src.customers WHERE customer_id=?", (cid,))
        if not mem.execute("SELECT 1 FROM customers").fetchone():
            raise ValueError("No such customer")
        mem.execute("INSERT INTO bookings SELECT * FROM src.bookings WHERE customer_id=?", (cid,))
        for t in ("payments", "damage_reports"):
            mem.execute(f"INSERT INTO {t} SELECT * FROM src.{t} WHERE booking_id IN ({mine})", (cid,))
        mem.execute("""INSERT INTO vehicles SELECT * FROM src.vehicles""")
        mem.execute("UPDATE payments SET remarks=NULL")  # internal staff notes

    # Everything the model sees is IST, with one spelling of Bengaluru
    for t, cols in {"customers": ["created_at"], "bookings": ["booked_at", "scheduled_start", "scheduled_end",
                    "actual_return_at", "cancelled_at"], "payments": ["paid_at"], "damage_reports": ["reported_at"]}.items():
        for c in cols:
            mem.execute(f"UPDATE {t} SET {c}=datetime({c},'+330 minutes')")
    mem.execute("UPDATE customers SET city='Bengaluru' WHERE lower(trim(city)) IN ('bengaluru','bangalore','blr')")
    if role == "customer":  # fleet operations data is internal
        mem.execute("UPDATE vehicles SET status=NULL, commissioned_on=NULL")
        mem.execute("UPDATE vehicles SET registration_no=NULL WHERE vehicle_id NOT IN (SELECT vehicle_id FROM bookings)")

    mem.commit()
    mem.execute("DETACH DATABASE src")
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
    mem.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
    return mem

def run_sql(db, sql, max_rows=50):
    deadline = time.time() + 2
    db.set_progress_handler(lambda: time.time() > deadline, 10_000)
    try:
        cur = db.execute(sql)  # sqlite3 rejects multiple statements
        rows = cur.fetchmany(max_rows + 1)
    except (sqlite3.Error, sqlite3.Warning) as e:
        return {"error": str(e)}
    cols = [c[0] for c in cur.description or []]
    return {"rows": [dict(zip(cols, r)) for r in rows[:max_rows]], "truncated": len(rows) > max_rows}
