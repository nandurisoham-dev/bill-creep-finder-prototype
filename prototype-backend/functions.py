from datetime import datetime, timedelta, timezone
from typing import List, Optional
import os
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from dotenv import load_dotenv
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, relationship

load_dotenv()

ACCESS_TOKEN_EXPIRY = 15  # minutes
REFRESH_TOKEN_EXPIRY = 7 * 24 * 60  # minutes (7 days)
SECRET_KEY = os.getenv("SECRET_KEY", "bill-creep-finder-secret-key")
ALGORITHM = "HS256"

ph = PasswordHasher()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "bill_creep.db")
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})

Base = declarative_base()


class Users(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True)
    user_name = Column(String, unique=True)
    password = Column(String)
    user_role = Column(String, default="user")


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    category = Column(String, default="Subscription")
    payment_method = Column(String, default="UPI AutoPay")
    promo_price = Column(Float, nullable=True)
    standard_price = Column(Float, nullable=True)
    promo_days_left = Column(Integer, nullable=True)
    status = Column(String, default="Active")
    created_at = Column(DateTime, default=datetime.now)

    bills = relationship("Bill", back_populates="subscription", cascade="all, delete-orphan")


class Bill(Base):
    __tablename__ = "bills"

    id = Column(Integer, primary_key=True)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id", ondelete="CASCADE"))
    billing_month = Column(String)
    total_amount = Column(Float)
    created_at = Column(DateTime, default=datetime.now)

    subscription = relationship("Subscription", back_populates="bills")
    items = relationship("BillItem", back_populates="bill", cascade="all, delete-orphan")


class BillItem(Base):
    __tablename__ = "bill_items"

    id = Column(Integer, primary_key=True)
    bill_id = Column(Integer, ForeignKey("bills.id", ondelete="CASCADE"))
    label = Column(String)
    amount = Column(Float)

    bill = relationship("Bill", back_populates="items")


Base.metadata.create_all(engine)


# --- Auth & JWT Helpers ---

def create_token(username: str, token_type: str, user_role: str = "user") -> str:
    expiry_minutes = ACCESS_TOKEN_EXPIRY if token_type == "access" else REFRESH_TOKEN_EXPIRY
    payload = {
        "username": username,
        "token_type": token_type,
        "user_role": user_role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes),
    }
    return jwt.encode(payload=payload, key=SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str, token_type: str):
    if not token:
        return False
    clean_token = token.replace("Bearer ", "").strip()
    try:
        payload = jwt.decode(jwt=clean_token, key=SECRET_KEY, algorithms=[ALGORITHM])
    except Exception:
        return False
    if payload.get("token_type") == token_type:
        return payload
    return False


def register_user(user_name: str, password: str, user_role: str = "user") -> bool:
    clean_username = (user_name or "").strip().lower()
    if not clean_username or not password:
        return False
    session = Session(engine)
    user_exists = session.query(Users).filter_by(user_name=clean_username).first()
    if user_exists is not None:
        session.close()
        return False
    session.add(Users(user_name=clean_username, password=ph.hash(password), user_role=user_role))
    session.commit()
    session.close()
    return True


def verify_login(username: str, password: str):
    clean_username = (username or "").strip().lower()
    session = Session(engine)
    user = session.query(Users).filter_by(user_name=clean_username).first()
    if user is None:
        session.close()
        return False
    try:
        ph.verify(user.password, password)
    except VerifyMismatchError:
        session.close()
        return False
    user_role = user.user_role if user.user_role else "user"
    session.close()
    access_token = create_token(username=clean_username, token_type="access", user_role=user_role)
    refresh_token = create_token(username=clean_username, token_type="refresh", user_role=user_role)
    return {"access_token": access_token, "refresh_token": refresh_token}


# --- Bill Creep Analytics & Demo Data ---

def calculate_creep_score(monthly_delta: float, pct_hike: float, has_new_fee: bool, promo_ended: bool) -> dict:
    if monthly_delta <= 0:
        return {"score": 0, "label": "Stable"}
    score = min(
        100,
        int(round(pct_hike * 2.2 + (monthly_delta / 10.0) + (15 if has_new_fee else 0) + (10 if promo_ended else 0))),
    )
    label = "High" if score >= 65 else ("Medium" if score >= 35 else "Low")
    return {"score": score, "label": label}


def get_action_playbook(payment_method: str) -> List[str]:
    pm = (payment_method or "").lower()
    if "upi" in pm:
        return [
            "Open your UPI app (GPay / PhonePe / Paytm) -> Profile -> Autopay / Mandates.",
            "Locate the merchant mandate, tap Pause or Revoke before the next billing cycle.",
            "Compare lower-tier plans on the provider portal before re-authorizing.",
        ]
    if "play" in pm or "google" in pm:
        return [
            "Open Google Play Store -> Profile icon -> Payments & subscriptions -> Subscriptions.",
            "Select the plan to switch tiers or tap Cancel subscription.",
            "Confirm cancellation to stop the next auto-debit.",
        ]
    if "apple" in pm or "ios" in pm:
        return [
            "Open iPhone Settings -> [Your Name] -> Subscriptions.",
            "Tap the active service -> See All Plans to downgrade or Cancel Subscription.",
        ]
    return [
        "Log in to the provider's billing settings and check active add-ons or admin fees.",
        "Request a retention discount or switch to a lower base tier before renewal.",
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
                    "reason": reason,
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
                "step_up_annual": round(step_up * 12, 2),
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
        "playbook": get_action_playbook(sub.payment_method),
    }


def seed_demo_data():
    session = Session(engine)
    if session.query(Subscription).count() > 0:
        session.close()
        return

    broadband = Subscription(
        name="ACT Fiber Broadband",
        category="Internet",
        payment_method="UPI AutoPay",
        status="Active",
    )
    session.add(broadband)
    session.flush()

    b1_oct = Bill(subscription_id=broadband.id, billing_month="Oct 2026", total_amount=999.0)
    session.add(b1_oct)
    session.flush()
    session.add_all([
        BillItem(bill_id=b1_oct.id, label="Base Plan (150 Mbps)", amount=1099.0),
        BillItem(bill_id=b1_oct.id, label="Intro Promo Discount", amount=-100.0),
    ])

    b1_nov = Bill(subscription_id=broadband.id, billing_month="Nov 2026", total_amount=1149.0)
    session.add(b1_nov)
    session.flush()
    session.add_all([
        BillItem(bill_id=b1_nov.id, label="Base Plan (150 Mbps)", amount=1099.0),
        BillItem(bill_id=b1_nov.id, label="Network Admin Fee", amount=50.0),
    ])

    cloud = Subscription(
        name="Cloud Drive 2TB",
        category="Cloud Storage",
        payment_method="Google Play",
        status="Active",
    )
    session.add(cloud)
    session.flush()

    b2_oct = Bill(subscription_id=cloud.id, billing_month="Oct 2026", total_amount=199.0)
    session.add(b2_oct)
    session.flush()
    session.add(BillItem(bill_id=b2_oct.id, label="2TB Storage Tier", amount=199.0))

    b2_nov = Bill(subscription_id=cloud.id, billing_month="Nov 2026", total_amount=279.0)
    session.add(b2_nov)
    session.flush()
    session.add(BillItem(bill_id=b2_nov.id, label="2TB Storage Tier", amount=279.0))

    ott = Subscription(
        name="StreamPlus 4K",
        category="OTT",
        payment_method="UPI AutoPay",
        promo_price=149.0,
        standard_price=299.0,
        promo_days_left=6,
        status="Active",
    )
    session.add(ott)
    session.flush()

    b3_nov = Bill(subscription_id=ott.id, billing_month="Nov 2026", total_amount=149.0)
    session.add(b3_nov)
    session.flush()
    session.add(BillItem(bill_id=b3_nov.id, label="Introductory 3-Month Offer", amount=149.0))

    session.commit()
    session.close()


def get_dashboard_data():
    session = Session(engine)
    subs = session.query(Subscription).all()
    analyzed = [analyze_subscription(s) for s in subs]
    session.close()

    total_annual_leak = round(sum(a["annual_leak"] for a in analyzed), 2)
    flagged_count = sum(1 for a in analyzed if a["monthly_delta"] > 0 and a["status"] == "Active")
    promo_alerts = [a for a in analyzed if a["promo_warning"] and a["status"] == "Active"]
    avg_creep = (
        round(sum(a["creep_score"] for a in analyzed if a["creep_score"] > 0) / max(1, flagged_count), 1)
        if flagged_count
        else 0
    )

    return {
        "total_annual_leak": total_annual_leak,
        "flagged_count": flagged_count,
        "promo_warnings_count": len(promo_alerts),
        "average_creep_score": avg_creep,
        "subscriptions": analyzed,
    }


def create_subscription_record(
    name: str,
    category: str,
    payment_method: str,
    promo_price: Optional[float],
    standard_price: Optional[float],
    promo_days_left: Optional[int],
):
    session = Session(engine)
    sub = Subscription(
        name=name,
        category=category,
        payment_method=payment_method,
        promo_price=promo_price,
        standard_price=standard_price,
        promo_days_left=promo_days_left,
        status="Active",
    )
    session.add(sub)
    session.commit()
    session.refresh(sub)
    result = analyze_subscription(sub)
    session.close()
    return result


def add_bill_record(sub_id: int, billing_month: str, items: List[dict]):
    session = Session(engine)
    sub = session.get(Subscription, sub_id)
    if sub is None:
        session.close()
        return None

    total = round(sum(item["amount"] for item in items), 2)
    bill = Bill(subscription_id=sub.id, billing_month=billing_month, total_amount=total)
    session.add(bill)
    session.flush()

    for item in items:
        session.add(BillItem(bill_id=bill.id, label=item["label"], amount=item["amount"]))

    session.commit()
    session.refresh(sub)
    result = analyze_subscription(sub)
    session.close()
    return result


def update_subscription_action(sub_id: int, status: str):
    session = Session(engine)
    sub = session.get(Subscription, sub_id)
    if sub is None:
        session.close()
        return None
    sub.status = status
    session.commit()
    session.refresh(sub)
    result = analyze_subscription(sub)
    session.close()
    return result


def reset_demo_records():
    session = Session(engine)
    session.query(BillItem).delete()
    session.query(Bill).delete()
    session.query(Subscription).delete()
    session.commit()
    session.close()
    seed_demo_data()


def purge_all_records():
    session = Session(engine)
    session.query(BillItem).delete()
    session.query(Bill).delete()
    session.query(Subscription).delete()
    session.commit()
    session.close()