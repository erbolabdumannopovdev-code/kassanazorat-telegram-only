import uuid
from typing import Any, Dict

PLANS_UZS = {
    "lite": {"name": "Lite (POS-Only, kamerasiz)", "monthly_uzs": 190_000, "per_register": False},
    "starter": {"name": "Starter", "monthly_uzs": 390_000, "per_register": False},
    "pro": {"name": "Pro", "monthly_uzs": 990_000, "per_register": False},
    "chain": {"name": "Chain", "monthly_uzs": 290_000, "per_register": True},
}


def calculate_subscription_amount(plan_code: str, billing_cycle: str, registers_count: int) -> Dict[str, Any]:
    plan = PLANS_UZS[plan_code]
    monthly = plan["monthly_uzs"] * (registers_count if plan["per_register"] else 1)
    if billing_cycle == "annual":
        # Yillikda 2 oy bepul (10 oylik to'lov)
        amount = monthly * 10
        discount_note = "Yillik obunada 2 oy bepul"
    else:
        amount = monthly
        discount_note = "Oylik to'lov"
    return {
        "plan_code": plan_code,
        "billing_cycle": billing_cycle,
        "registers_count": registers_count,
        "amount_uzs": float(amount),
        "discount_note": discount_note,
    }


def create_sandbox_payment_checkout(provider: str, subscription_id: int, amount_uzs: float) -> Dict[str, Any]:
    """Payme / Click / Uzum adapter skeleton — strictly sandbox, no real payment."""
    tx_id = f"{provider}-sbx-{uuid.uuid4().hex[:10]}"
    return {
        "mode": "sandbox",
        "provider": provider,
        "transaction_id": tx_id,
        "subscription_id": subscription_id,
        "amount_uzs": amount_uzs,
        "checkout_url": f"https://sandbox.{provider}.uz/checkout/{tx_id}",
        "note": "Haqiqiy to'lov yo'q: sandbox integratsiya skeleti.",
    }
