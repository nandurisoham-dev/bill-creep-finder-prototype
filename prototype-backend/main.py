from typing import List, Optional
from fastapi import FastAPI, HTTPException, Body, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import functions

app = FastAPI(title="Bill Creep Finder API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

functions.seed_demo_data()


class Users(BaseModel):
    user_name: str
    password: str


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
    status: str


@app.post("/auth/register")
def register_user(user: Users):
    if functions.register_user(user_name=user.user_name, password=user.password, user_role="user") is True:
        return {"message": "user registered successfully"}
    raise HTTPException(status_code=400, detail="Username already exists")


@app.post("/auth/login")
def login(username=Body(), password=Body()):
    tokens = functions.verify_login(username=username, password=password)
    if not tokens:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return tokens


@app.post("/auth/refresh")
def refresh(refresh_token: str = Body(..., embed=True)):
    payload = functions.verify_token(token=refresh_token, token_type="refresh")
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or Expired Token")
    username = payload.get("username")
    user_role = payload.get("user_role", "user")
    access_token = functions.create_token(username=username, token_type="access", user_role=user_role)
    new_refresh_token = functions.create_token(username=username, token_type="refresh", user_role=user_role)
    return {"access_token": access_token, "refresh_token": new_refresh_token}


@app.get("/dashboard")
def get_dashboard(token=Header(None)):
    return functions.get_dashboard_data()


@app.post("/subscriptions")
def create_subscription(payload: SubscriptionCreate, token=Header(None)):
    return functions.create_subscription_record(
        name=payload.name,
        category=payload.category,
        payment_method=payload.payment_method,
        promo_price=payload.promo_price,
        standard_price=payload.standard_price,
        promo_days_left=payload.promo_days_left,
    )


@app.post("/subscriptions/{sub_id}/bills")
def add_bill(sub_id: int, payload: BillCreate, token=Header(None)):
    result = functions.add_bill_record(
        sub_id=sub_id,
        billing_month=payload.billing_month,
        items=[item.model_dump() for item in payload.items],
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return result


@app.patch("/subscriptions/{sub_id}/action")
def log_user_action(sub_id: int, payload: ActionUpdate, token=Header(None)):
    if payload.status not in {"Active", "Downgraded", "Cancelled"}:
        raise HTTPException(status_code=400, detail="Invalid status")
    result = functions.update_subscription_action(sub_id=sub_id, status=payload.status)
    if result is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return result


@app.post("/reset-demo")
def reset_demo(token=Header(None)):
    functions.reset_demo_records()
    return {"message": "Demo data reset"}


@app.delete("/purge")
def purge_data(token=Header(None)):
    functions.purge_all_records()
    return {"message": "All user bill records permanently deleted"}