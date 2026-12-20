"""Quarterly gifts: who is ranked, who may win, and what the winner sees."""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.application.services import reward_service
from app.application.services.reward_service import _quarter_end, _quarter_start
from app.domain.value_objects.statuses import OrderStatus, PaymentStatus, RefundStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.identity import User
from app.infrastructure.persistence.models.payments import Payment, Refund
from app.infrastructure.persistence.models.sellers import Seller
from app.infrastructure.persistence.models.system import Notification
from tests.test_sellers import signup

API = "/api/v1"
THIS = _quarter_start(utcnow().date())
# Two quarters back: its 15 days of waiting are over whatever the day the tests run.
LAST = _quarter_start(_quarter_start(THIS - timedelta(1)) - timedelta(1))
PAID = datetime.combine(LAST, datetime.min.time())


class Race:
    def __init__(self, app, shop) -> None:
        self.database = app.extensions["container"].database
        self.shop = shop
        self.sellers: dict[str, int] = {}
        self.headers: dict[str, dict[str, str]] = {}
        self.orders = 0
        product = shop.product(shop.brand())
        shop.offer(product, shop.supplier())
        assert shop.publish(product).status_code == 204
        self.gift = product

    def seller(self, name: str, *totals: str, paid_at: datetime = PAID) -> int:
        """A seller with one paid order for each amount. Returns the last order."""

        if name not in self.sellers:
            self.headers[name] = signup(self.shop.client, f"{name}@example.com")
            body = {"slug": name, "display_name": name.title()}
            path = f"{API}/account/seller"
            made = self.shop.client.post(path, json=body, headers=self.headers[name])
            assert made.status_code == 201
        last = 0
        with self.database.session() as session:
            seller = session.query(Seller).filter_by(slug=name).one()
            self.sellers[name] = seller.id
            customer = session.query(User).filter_by(email=f"{name}@example.com").one().customer
            for total in totals:
                self.orders += 1
                order = Order(
                    number=f"R-{self.orders}",
                    customer_id=customer.id,
                    status=OrderStatus.DELIVERED,
                    currency="CAD",
                    subtotal=Decimal(total),
                    total=Decimal(total) + 10,  # shipping never counts
                    shipping_address={},
                    idempotency_key=f"r-{self.orders}",
                    seller_id=seller.id,
                    paid_at=paid_at,
                )
                session.add(order)
                session.flush()
                last = order.id
        return last

    def refund(self, order_id: int, amount: str) -> None:
        with self.database.session() as session:
            payment = Payment(
                order_id=order_id,
                provider="stripe",
                provider_payment_id=f"cs-{order_id}",
                status=PaymentStatus.PARTIALLY_REFUNDED,
                amount=Decimal("5000"),
                currency="CAD",
            )
            payment.refunds = [
                Refund(
                    idempotency_key=f"k-{order_id}",
                    amount=Decimal(amount),
                    status=RefundStatus.SUCCEEDED,
                )
            ]
            session.add(payment)

    def call(self, method: str, path: str, body=None, headers=None):
        return self.shop.client.open(
            f"{API}{path}", method=method, json=body, headers=headers or self.shop.headers
        )

    def page(self, basis: str = "SALES", period=LAST) -> dict:
        response = self.call("GET", f"/admin/rewards?period={period}&basis={basis}")
        assert response.status_code == 200, response.json
        return response.json

    def ranked(self, basis: str = "SALES") -> list[tuple]:
        return [
            (r["display_name"], r["orders"], r["revenue"], r["eligible"])
            for r in self.page(basis)["ranking"]
        ]

    def award(self, name: str, basis: str = "SALES", **changes):
        body = {
            "seller_id": self.sellers[name],
            "period": LAST.isoformat(),
            "basis": basis,
            "product_id": self.gift,
        }
        return self.call("POST", "/admin/rewards", body | changes)


@pytest.fixture
def race(app, shop) -> Race:
    return Race(app, shop)


def test_quarters():
    starts = {_quarter_start(datetime(2028, month, 28).date()).isoformat() for month in (1, 2, 3)}
    assert starts == {"2028-01-01"}
    ends = [
        _quarter_end(datetime(2028, month, 1).date()).isoformat()[5:] for month in (1, 4, 7, 10)
    ]
    assert ends == ["03-31", "06-30", "09-30", "12-31"]


def test_two_rankings_without_refunds_or_other_quarters(race):
    race.seller("ana", *["10"] * 7)
    back = race.seller("bea", *["100"] * 6)
    race.seller("cleo", *["900"] * 4)  # under five sales
    race.seller("dora", *["20"] * 5)
    race.seller("eva", *["10"] * 5)
    race.seller("cleo", "50", paid_at=PAID - timedelta(seconds=1))
    race.seller("cleo", "50", paid_at=datetime.combine(_quarter_end(LAST), datetime.max.time()))
    race.seller("cleo", "50", paid_at=datetime.combine(THIS, datetime.min.time()))
    race.refund(back, "100")  # wholly returned: no longer a sale

    # Equal numbers of sales: the larger revenue goes first.
    assert race.ranked() == [
        ("Ana", 7, "70.00", True),
        ("Cleo", 5, "3650.00", True),
        ("Bea", 5, "500.00", True),
        ("Dora", 5, "100.00", False),
        ("Eva", 5, "50.00", False),
    ]
    assert [row[0] for row in race.ranked("REVENUE")] == ["Cleo", "Bea", "Dora", "Ana", "Eva"]

    partly = race.seller("eva", "40")
    race.refund(partly, "15")
    assert ("Eva", 6, "75.00", True) in race.ranked()

    path = f"/admin/sellers/{race.sellers['ana']}"
    assert race.call("PATCH", path, {"is_active": False}).status_code == 204
    assert "Ana" not in [row[0] for row in race.ranked()]


def test_a_gift_is_given_once_followed_and_shown_to_the_winner(race, app):
    race.seller("ana", *["10"] * 5)
    race.seller("bea", *["10"] * 4)

    assert race.award("bea").json["code"] == "reward_not_eligible"
    assert race.award("ana", product_id=999).status_code == 404
    assert race.award("ana", period=THIS.isoformat()).json["code"] == "reward_not_open"
    assert race.award("ana", period=(LAST + timedelta(1)).isoformat()).status_code == 422
    assert race.award("ana", basis="LUCK").status_code == 422
    given = race.award("ana")
    assert given.status_code == 201
    assert race.award("ana", "REVENUE").json["code"] == "reward_exists"

    (reward,) = race.page()["rewards"]
    assert (reward["place"], reward["gift"], reward["delivered"]) == (1, "Silk Wig", False)
    assert race.page()["ranking"][0]["rewarded"] is True
    mine = race.call("GET", "/account/seller", headers=race.headers["ana"]).json["rewards"]
    assert mine[0]["gift"] == "Silk Wig" and "revenue" not in mine[0]
    assert race.call("GET", "/account/seller", headers=race.headers["bea"]).json["rewards"] == []

    path = f"/admin/rewards/{given.json['id']}"
    assert race.call("PATCH", path, {"delivered": True}).status_code == 204
    assert race.page()["rewards"][0]["delivered"] is True
    assert race.call("DELETE", path).json["code"] == "reward_delivered"
    assert race.call("PATCH", path, {"delivered": False}).status_code == 204
    assert race.call("DELETE", path).status_code == 204
    assert race.page()["rewards"] == []
    with race.database.session() as session:
        assert session.query(Notification).filter_by(kind="seller.reward").count() == 0
    assert race.award("ana", "REVENUE").status_code == 201  # corrected


def test_the_winner_is_told_in_both_languages(race, app):
    race.seller("ana", *["10"] * 5)
    assert race.award("ana", "REVENUE").status_code == 201
    service = app.extensions["container"].notification_service
    sent = []
    service._send = lambda *mail: sent.append(mail)
    service.send_pending()
    to, subject, text = next(mail for mail in sent if "cadeau" in mail[1])
    assert to == "ana@example.com" and "gift" in subject
    assert "chiffre d'affaires" in text and "by revenue" in text
    assert text.count("Silk Wig") == 2 and "/vendeur" in text and "/en/vendeur" in text


def test_the_wait_lets_returns_come_in(race, monkeypatch):
    race.seller("ana", *["10"] * 5)
    assert race.page()["open"] is True and race.page(period=THIS)["open"] is False
    monkeypatch.setattr(reward_service, "WAIT", timedelta(days=400))
    assert race.page()["open"] is False
    assert race.award("ana").json["code"] == "reward_not_open"


def test_without_a_period_the_last_finished_quarter_is_shown(race):
    page = race.call("GET", "/admin/rewards").json
    assert page["start"] == _quarter_start(THIS - timedelta(1)).isoformat()
    assert page["basis"] == "SALES" and page["quarters"][0] == THIS.isoformat()
    assert race.call("GET", "/admin/rewards?period=2026-02-01").status_code == 422
