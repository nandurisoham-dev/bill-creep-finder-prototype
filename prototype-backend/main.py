from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
import functions as fn

app = FastAPI(title="Bill Creep Finder — Prototype API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    fn.init_db()
    db = fn.SessionLocal()
    try:
        fn.seed_demo_data(db)
    finally:
        db.close()


class LineItemIn(BaseModel):
    label: str
    amount: float


class SubscriptionCreate(BaseModel):
    name: str
    category: str = "Subscription"
    payment_method: str = "UPI AutoPay"
    promo_price: Optional[float] = None
    standard_price: Optional[float] = None
    promo_days_left: Optional[int] = None


class BillCreate(BaseModel):
    billing_month: str
    items: List[LineItemIn]


class ActionUpdate(BaseModel):
    status: str  # Active | Downgraded | Cancelled


@app.get("/dashboard")
def get_dashboard(db: Session = Depends(fn.get_db)):
    subs = db.query(fn.Subscription).all()
    analyzed = [fn.analyze_subscription(s) for s in subs]

    total_annual_leak = round(sum(a["annual_leak"] for a in analyzed), 2)
    flagged_count = sum(1 for a in analyzed if a["monthly_delta"] > 0 and a["status"] == "Active")
    promo_alerts = [a for a in analyzed if a["promo_warning"] and a["status"] == "Active"]
    avg_creep = round(
        sum(a["creep_score"] for a in analyzed if a["creep_score"] > 0) / max(1, flagged_count), 1
    ) if flagged_count else 0

    return {
        "total_annual_leak": total_annual_leak,
        "flagged_count": flagged_count,
        "promo_warnings_count": len(promo_alerts),
        "average_creep_score": avg_creep,
        "subscriptions": analyzed
    }


@app.post("/subscriptions")
def create_subscription(payload: SubscriptionCreate, db: Session = Depends(fn.get_db)):
    sub = fn.Subscription(**payload.model_dump())
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return fn.analyze_subscription(sub)


@app.post("/subscriptions/{sub_id}/bills")
def add_bill(sub_id: int, payload: BillCreate, db: Session = Depends(fn.get_db)):
    sub = db.query(fn.Subscription).filter(fn.Subscription.id == sub_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    total = round(sum(item.amount for item in payload.items), 2)
    bill = fn.Bill(subscription_id=sub.id, billing_month=payload.billing_month, total_amount=total)
    db.add(bill)
    db.flush()

    for item in payload.items:
        db.add(fn.BillItem(bill_id=bill.id, label=item.label, amount=item.amount))

    db.commit()
    db.refresh(sub)
    return fn.analyze_subscription(sub)


@app.patch("/subscriptions/{sub_id}/action")
def log_user_action(sub_id: int, payload: ActionUpdate, db: Session = Depends(fn.get_db)):
    sub = db.query(fn.Subscription).filter(fn.Subscription.id == sub_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    if payload.status not in {"Active", "Downgraded", "Cancelled"}:
        raise HTTPException(status_code=400, detail="Invalid status")

    sub.status = payload.status
    db.commit()
    db.refresh(sub)
    return fn.analyze_subscription(sub)


@app.post("/reset-demo")
def reset_demo_data(db: Session = Depends(fn.get_db)):
    db.query(fn.BillItem).delete()
    db.query(fn.Bill).delete()
    db.query(fn.Subscription).delete()
    db.commit()
    fn.seed_demo_data(db)
    return {"message": "Demo data reset"}


@app.delete("/purge")
def purge_all_data(db: Session = Depends(fn.get_db)):
    db.query(fn.BillItem).delete()
    db.query(fn.Bill).delete()
    db.query(fn.Subscription).delete()
    db.commit()
    return {"message": "All user bill records permanently deleted"}