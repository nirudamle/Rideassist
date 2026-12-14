"""Deterministic charges from RW-POL-04 v2.1. The LLM must not do this arithmetic."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from math import ceil

GST = Decimal("0.18")
LATE_MULTIPLIER = Decimal("1.5")             # clause 1.2
GRACE_SECONDS = {"GOLD": 30 * 60}            # Annexure A
LOW_BATTERY_PCT, LOW_BATTERY_FEE = 10, Decimal("150")  # section 2

def money(x):
    return float(x.quantize(Decimal("0.01"), ROUND_HALF_UP))

def return_charges(scheduled_end, actual_return_at, hourly_rate, tier, vehicle_type, battery_pct):
    if actual_return_at is None:
        return {"status": "not_returned"}
    parse = datetime.fromisoformat
    late = (parse(actual_return_at) - parse(scheduled_end)).total_seconds()
    hours = 0 if late <= GRACE_SECONDS.get(tier, 0) else ceil(late / 3600)
    late_fee = hours * LATE_MULTIPLIER * Decimal(str(hourly_rate))
    low = vehicle_type.startswith("EV_") and battery_pct is not None and battery_pct < LOW_BATTERY_PCT
    battery_fee = LOW_BATTERY_FEE if low else Decimal(0)
    total = late_fee + battery_fee
    return {"minutes_late": max(0, late / 60), "hours_charged": hours, "late_fee": money(late_fee),
            "battery_fee": money(battery_fee), "gst": money(total * GST),
            "total": money(total * (1 + GST)), "source": "RW-POL-04 v2.1, s.1, s.2, Annexure A"}

# Cancellation: (minimum hours before pickup, % refunded). Booking time (IST) picks the version.
V2_FROM = datetime(2026, 7, 1)
SLABS = {"RW-POL-02 v1": [(24, 100), (6, 50)],
         "RW-POL-03 v2": [(48, 100), (12, 75), (2, 25)]}

def refund(booked_at, scheduled_start, cancel_at, paid, gst_paid, by_ridewise=False):
    """All times IST."""
    parse = datetime.fromisoformat
    version = "RW-POL-03 v2" if parse(booked_at) >= V2_FROM else "RW-POL-02 v1"
    notice = (parse(scheduled_start) - parse(cancel_at)).total_seconds() / 3600
    pct = 100 if by_ridewise else next((p for h, p in SLABS[version] if notice >= h), 0)
    share = Decimal(pct) / 100
    amount, gst = Decimal(str(paid)) * share, Decimal(str(gst_paid)) * share
    return {"policy": version, "hours_before_pickup": round(notice, 2), "refund_pct": pct,
            "refund": money(amount), "gst_refund": money(gst), "total": money(amount + gst)}

def rental_charge(hours, hourly_rate, daily_rate):
    """RW-POL-01 clause 4.1."""
    days, rest = divmod(int(hours), 24)
    base = Decimal(str(days * daily_rate + min(rest * hourly_rate, daily_rate)))
    return {"rental": money(base), "gst": money(base * GST), "total": money(base * (1 + GST)),
            "source": "RW-POL-01 v3.0, clause 4"}
