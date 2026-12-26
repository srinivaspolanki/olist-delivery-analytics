"""Features for the bad-review model.

Rule: a feature may only use facts that were known on the day the prediction
is made. Seller history, for example, only counts earlier orders whose
result was already known when the new order was placed.
"""
import numpy as np
import pandas as pd

CATEGORICAL = ["main_category", "customer_state", "main_seller_state", "payment_type"]

AT_SHIPPING = [
    "sales", "freight", "freight_share", "n_items", "n_sellers", "installments",
    "weight_g", "volume_cm3", "photos", "description_length", "distance_km",
    "same_state", "promised_days", "dispatch_days", "shipped_late", "days_left_at_shipping",
    "seller_past_orders", "seller_past_bad_rate", "seller_past_late_rate", "state_recent_late_rate",
]
AT_SURVEY = AT_SHIPPING + ["arrived_by_survey", "days_late_at_survey", "days_waited_at_survey"]


def _past_rate(orders, flag, known_on, base, prior_weight=20):
    """Seller's share of `flag` among orders whose result was known before each purchase."""
    events = (
        orders.dropna(subset=[flag, known_on])
        .assign(value=lambda d: d[flag].astype(float), when=lambda d: d[known_on].astype("datetime64[ns]"))
        .sort_values("when")
    )
    groups = events.groupby("main_seller_id")["value"]
    events = events.assign(count=groups.cumcount() + 1, total=groups.cumsum())
    left = orders[["order_id", "main_seller_id", "purchased_at"]].copy()
    left["when"] = left["purchased_at"].astype("datetime64[ns]")
    merged = pd.merge_asof(
        left.sort_values("when"), events[["when", "main_seller_id", "count", "total"]],
        on="when", by="main_seller_id", allow_exact_matches=False,
    ).set_index("order_id").reindex(orders["order_id"])
    count, total = merged["count"].fillna(0), merged["total"].fillna(0)
    # Sellers with little history are pulled towards the overall average
    return count.to_numpy(), ((total + prior_weight * base) / (count + prior_weight)).to_numpy()


def _recent_state_late_rate(orders, base, days=28, prior_weight=50):
    """Late rate in the customer's state for promises that fell due in the last 28 days."""
    due = orders.assign(day=orders["promised_date"].astype("datetime64[ns]"), late=orders["is_late"].astype(float))
    calendar = pd.date_range(orders["purchased_at"].min().normalize() - pd.Timedelta(days=days),
                             max(due["day"].max(), orders["purchased_at"].max().normalize()))
    table = due.pivot_table(index="day", columns="customer_state", values="late", aggfunc=["sum", "count"])
    table = table.reindex(calendar).fillna(0).rolling(days, min_periods=1).sum().shift(1).fillna(0)
    rate = (table["sum"] + prior_weight * base) / (table["count"] + prior_weight)
    lookup = rate.stack()
    keys = pd.MultiIndex.from_arrays([orders["purchased_at"].dt.normalize(), orders["customer_state"]])
    return lookup.reindex(keys).fillna(base).to_numpy()


def build(orders: pd.DataFrame, train_end) -> pd.DataFrame:
    """Add the model features. Overall averages come from the training period only."""
    d = orders.sort_values(["purchased_at", "order_id"]).reset_index(drop=True).copy()
    for column in ("promised_date", "survey_date"):
        d[column] = pd.to_datetime(d[column])
    d["is_late"] = d["is_late"].astype(bool)
    d["freight_share"] = d["freight"] / (d["sales"] + d["freight"])
    d["same_state"] = (d["customer_state"] == d["main_seller_state"]).astype(int)
    d["shipped_late"] = d["shipped_late"].astype("boolean").astype("float")
    d["days_left_at_shipping"] = (d["promised_date"] - d["shipped_at"].dt.normalize()).dt.days

    train = d[d["purchased_at"] < pd.Timestamp(train_end)]
    base_late = train["is_late"].astype(float).mean()
    base_bad = train["is_bad_review"].astype(float).mean()

    # A late delivery is known once the promised date has passed or the parcel has arrived
    d["late_known"] = np.minimum(d["promised_date"] + pd.Timedelta(days=1), d["delivered_at"].dt.normalize() + pd.Timedelta(days=1))
    d["review_known"] = d["survey_date"] + pd.Timedelta(days=3)
    d["seller_past_orders"], d["seller_past_late_rate"] = _past_rate(d, "is_late", "late_known", base_late)
    _, d["seller_past_bad_rate"] = _past_rate(d, "is_bad_review", "review_known", base_bad)
    d["state_recent_late_rate"] = _recent_state_late_rate(d, base_late)

    # What was true on the day the survey was sent
    arrived = d["delivered_at"].dt.normalize() <= d["survey_date"]
    seen_until = d["delivered_at"].dt.normalize().where(arrived, d["survey_date"])
    d["arrived_by_survey"] = arrived.astype(int)
    d["days_late_at_survey"] = (seen_until - d["promised_date"]).dt.days
    d["days_waited_at_survey"] = (seen_until - d["purchased_at"].dt.normalize()).dt.days
    for column in CATEGORICAL:
        d[column] = d[column].fillna("Unknown").astype(str)
    return d
