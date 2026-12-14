from datetime import datetime, timedelta, timezone
from access import run_sql
from fees import GST, refund, rental_charge, return_charges

def now_ist():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S")

def booking_details(db, booking_id):
    """Everything about one booking, with charges computed in code."""
    bid = str(booking_id).strip().upper()
    def rows(sql):
        cur = db.execute(sql, (bid,))
        return [dict(zip([c[0] for c in cur.description], r)) for r in cur]
    found = rows("""SELECT b.*, v.model, v.vehicle_type, v.hub_name, v.hourly_rate, c.customer_tier
        FROM bookings b JOIN vehicles v USING(vehicle_id) JOIN customers c USING(customer_id) WHERE booking_id=?""")
    if not found:
        return {"error": "No such booking is visible in this session."}
    b = found[0]
    pays = rows("SELECT * FROM payments WHERE booking_id=? ORDER BY paid_at")
    ok = [p for p in pays if p["payment_status"] == "SUCCESS"]
    paid = sum(p["amount"] for p in ok if p["payment_type"] == "BOOKING")
    gst = sum(p["gst_amount"] for p in ok if p["payment_type"] == "BOOKING")
    damage = rows("SELECT * FROM damage_reports WHERE booking_id=?")
    out = {"booking": b, "payments": pays, "damage_reports": damage,
           "rental_paid_excl_gst": paid, "rental_gst_paid": gst,
           "damage_due_incl_gst": round(sum(d["assessed_cost"] for d in damage
                                            if d["claim_status"] == "CHARGED") * float(1 + GST), 2)}

    out["total_paid_incl_gst"] = round(sum(p["amount"] + p["gst_amount"] for p in ok
                                           if p["payment_type"] in ("BOOKING", "PENALTY")), 2)
    status = b["booking_status"]
    if status in ("CNL_U", "CNL_S") and b["cancelled_at"]:
        out["refund_due_under_policy"] = refund(b["booked_at"], b["scheduled_start"], b["cancelled_at"],
                                                paid, gst, status == "CNL_S")
    elif status == "UPC" and b["scheduled_start"] > now_ist():
        out["refund_if_cancelled_now"] = refund(b["booked_at"], b["scheduled_start"], now_ist(), paid, gst)
    elif status == "NSH":
        out["refund_due_under_policy"] = "none (no-show)"
    if status in ("UPC", "ONG") and b["scheduled_end"] < now_ist():
        out["warning"] = "Scheduled end has passed but status was not updated. Tell the user and suggest support."
    if b["actual_return_at"]:
        out["return_charges_due_under_policy"] = return_charges(
            b["scheduled_end"], b["actual_return_at"], b["hourly_rate"], b["customer_tier"],
            b["vehicle_type"], b["return_battery_pct"])
    return out

def quote(db, model, hours):
    r = db.execute("SELECT model, hourly_rate, daily_rate FROM vehicles WHERE lower(model) LIKE ?",
                   (f"%{str(model).lower()}%",)).fetchall()
    if len({x[0] for x in r}) != 1:
        return {"error": "Model not found or ambiguous", "matches": sorted({x[0] for x in r})}
    if int(hours) < 2:
        return {"error": "Minimum rental is 2 hours"}
    return {"model": r[0][0], **rental_charge(hours, r[0][1], r[0][2])}

def _spec(name, desc, **props):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": v} for k, v in props.items()}, "required": list(props)}}}

SPECS = [
    _spec("booking_details", "Records, refund, late, battery and damage amounts for one booking.", booking_id="string"),
    _spec("quote", "Rental price for a vehicle model and whole number of hours.", model="string", hours="integer"),
    _spec("run_sql", "One read-only SQLite SELECT, for lists, counts and totals.", sql="string"),
]

def call(db, name, args):
    fn = {"booking_details": booking_details, "quote": quote, "run_sql": run_sql}.get(name)
    try:
        return fn(db, **args) if fn else {"error": "unknown tool"}
    except Exception as e:
        return {"error": f"bad arguments: {type(e).__name__}"}
