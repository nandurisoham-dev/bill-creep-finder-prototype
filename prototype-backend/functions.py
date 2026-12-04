import os
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "bill_creep.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    category = Column(String, default="Subscription")
    payment_method = Column(String, default="UPI AutoPay")
    promo_price = Column(Float, nullable=True)
    standard_price = Column(Float, nullable=True)
    promo_days_left = Column(Integer, nullable=True)
    status = Column(String, default="Active")  # Active | Downgraded | Cancelled
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    bills = relationship("Bill", back_populates="subscription", cascade="all, delete-orphan")


class Bill(Base):
    __tablename__ = "bills"

    id = Column(Integer, primary_key=True, index=True)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False)
    billing_month = Column(String, nullable=False)
    total_amount = Column(Float, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    subscription = relationship("Subscription", back_populates="bills")
    items = relationship("BillItem", back_populates="bill", cascade="all, delete-orphan")


class BillItem(Base):
    __tablename__ = "bill_items"

    id = Column(Integer, primary_key=True, index=True)
    bill_id = Column(Integer, ForeignKey("bills.id", ondelete="CASCADE"), nullable=False)
    label = Column(String, nullable=False)
    amount = Column(Float, nullable=False)

    bill = relationship("Bill", back_populates="items")


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def calculate_creep_score(monthly_delta: float, pct_hike: float, has_new_fee: bool, promo_ended: bool) -> dict:
    if monthly_delta <= 0:
        return {"score": 0, "label": "Stable"}
    score = min(100, int(round(pct_hike * 2.2 + (monthly_delta / 10.0) + (15 if has_new_fee else 0) + (10 if promo_ended else 0))))
    label = "High" if score >= 65 else ("Medium" if score >= 35 else "Low")
    return {"score": score, "label": label}


def get_action_playbook(payment_method: str) -> List[str]:
    pm = (payment_method or "").lower()
    if "upi" in pm:
        return [
            "Open your UPI app (GPay / PhonePe / Paytm) → Profile → Autopay / Mandates.",
            "Locate the merchant mandate, tap Pause or Revoke before the next billing cycle.",
            "Compare lower-tier plans on the provider portal before re-authorizing."
        ]
    if "play" in pm or "google" in pm:
        return [
            "Open Google Play Store → Profile icon → Payments & subscriptions → Subscriptions.",
            "Select the plan to switch tiers or tap Cancel subscription.",
            "Confirm cancellation to stop the next auto-debit."
        ]
    if "apple" in pm or "ios" in pm:
        return [
            "Open iPhone Settings → [Your Name] → Subscriptions.",
            "Tap the active service → See All Plans to downgrade or Cancel Subscription."
        ]
    return [
        "Log in to the provider's billing settings and check active add-ons or admin fees.",
        "Request a retention discount or switch to a lower base tier before renewal."
    ]


def analyze_subscription(sub: Subscription) -> dict:
    ordered_bills = sorted(sub.bills, key=lambda b: b.id)
    latest = ordered_bills[-1] if ordered_bills else None
    previous = ordered_bills[-2] if len(ordered_bills) >= 2 else None

    monthly_delta = 0.0
    pct_hike = 0.0
    annual_leak = 0.0
    line_diffs = []
    has_new_fee = False
    promo_ended = False

    if latest and previous:
        monthly_delta = round(latest.total_amount - previous.total_amount, 2)
        if previous.total_amount > 0:
            pct_hike = round((monthly_delta / previous.total_amount) * 100, 1)
        if monthly_delta > 0 and sub.status == "Active":
            annual_leak = round(monthly_delta * 12, 2)

        prev_map = {item.label: item.amount for item in previous.items}
        curr_map = {item.label: item.amount for item in latest.items}
        all_labels = list(dict.fromkeys(list(prev_map.keys()) + list(curr_map.keys())))

        for label in all_labels:
            old_val = prev_map.get(label, 0.0)
            new_val = curr_map.get(label, 0.0)
            diff = round(new_val - old_val, 2)
            if diff != 0:
                if old_val < 0 and new_val == 0:
                    reason = f"Promo discount ended (+₹{abs(diff):.0f})"
                    promo_ended = True
                elif old_val == 0 and new_val > 0:
                    reason = f"New charge added: {label} (+₹{diff:.0f})"
                    has_new_fee = True
                elif diff > 0:
                    reason = f"{label} increased (+₹{diff:.0f})"
                else:
                    reason = f"{label} reduced (-₹{abs(diff):.0f})"
                line_diffs.append({
                    "label": label,
                    "previous": old_val,
                    "current": new_val,
                    "delta": diff,
                    "reason": reason
                })

    creep = calculate_creep_score(monthly_delta, pct_hike, has_new_fee, promo_ended)
    promo_warning = None
    if sub.promo_days_left is not None and sub.promo_price is not None and sub.standard_price is not None:
        step_up = round(sub.standard_price - sub.promo_price, 2)
        if step_up > 0:
            promo_warning = {
                "days_left": sub.promo_days_left,
                "promo_price": sub.promo_price,
                "standard_price": sub.standard_price,
                "step_up_monthly": step_up,
                "step_up_annual": round(step_up * 12, 2)
            }

    return {
        "id": sub.id,
        "name": sub.name,
        "category": sub.category,
        "payment_method": sub.payment_method,
        "status": sub.status,
        "previous_month": previous.billing_month if previous else None,
        "previous_total": previous.total_amount if previous else None,
        "latest_month": latest.billing_month if latest else None,
        "latest_total": latest.total_amount if latest else None,
        "monthly_delta": monthly_delta,
        "pct_hike": pct_hike,
        "annual_leak": annual_leak,
        "creep_score": creep["score"],
        "creep_label": creep["label"],
        "line_diffs": line_diffs,
        "promo_warning": promo_warning,
        "playbook": get_action_playbook(sub.payment_method)
    }


def seed_demo_data(db: Session):
    if db.query(Subscription).count() > 0:
        return

    # Demo 1: Fiber Broadband (₹999 -> ₹1,149)
    broadband = Subscription(
        name="ACT Fiber Broadband",
        category="Internet",
        payment_method="UPI AutoPay",
        status="Active"
    )
    db.add(broadband)
    db.flush()

    b1_oct = Bill(subscription_id=broadband.id, billing_month="Oct 2026", total_amount=999.0)
    db.add(b1_oct)
    db.flush()
    db.add_all([
        BillItem(bill_id=b1_oct.id, label="Base Plan (150 Mbps)", amount=1099.0),
        BillItem(bill_id=b1_oct.id, label="Intro Promo Discount", amount=-100.0),
    ])

    b1_nov = Bill(subscription_id=broadband.id, billing_month="Nov 2026", total_amount=1149.0)
    db.add(b1_nov)
    db.flush()
    db.add_all([
        BillItem(bill_id=b1_nov.id, label="Base Plan (150 Mbps)", amount=1099.0),
        BillItem(bill_id=b1_nov.id, label="Network Admin Fee", amount=50.0),
    ])

    # Demo 2: Cloud Storage (₹199 -> ₹279)
    cloud = Subscription(
        name="Cloud Drive 2TB",
        category="Cloud Storage",
        payment_method="Google Play",
        status="Active"
    )
    db.add(cloud)
    db.flush()

    b2_oct = Bill(subscription_id=cloud.id, billing_month="Oct 2026", total_amount=199.0)
    db.add(b2_oct)
    db.flush()
    db.add(BillItem(bill_id=b2_oct.id, label="2TB Storage Tier", amount=199.0))

    b2_nov = Bill(subscription_id=cloud.id, billing_month="Nov 2026", total_amount=279.0)
    db.add(b2_nov)
    db.flush()
    db.add(BillItem(bill_id=b2_nov.id, label="2TB Storage Tier", amount=279.0))

    # Demo 3: OTT Intro Promo Warning
    ott = Subscription(
        name="StreamPlus 4K",
        category="OTT",
        payment_method="UPI AutoPay",
        promo_price=149.0,
        standard_price=299.0,
        promo_days_left=6,
        status="Active"
    )
    db.add(ott)
    db.flush()

    b3_nov = Bill(subscription_id=ott.id, billing_month="Nov 2026", total_amount=149.0)
    db.add(b3_nov)
    db.flush()
    db.add(BillItem(bill_id=b3_nov.id, label="Introductory 3-Month Offer", amount=149.0))

    db.commit()