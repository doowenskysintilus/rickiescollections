"""Seller classes and quarterly gifts: who moves, what they earn, what they choose."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal as D

import pytest

from app.application.services.seller_program import (
    DEFAULT,
    Results,
    gift_for,
    line_commission,
    opens_on,
    quarter_end,
    quarter_start,
    refund_commission,
)
from app.domain.value_objects.statuses import OrderStatus, PaymentStatus, RefundStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order, OrderItem
from app.infrastructure.persistence.models.identity import User
from app.infrastructure.persistence.models.payments import Payment, Refund
from app.infrastructure.persistence.models.sellers import Seller, SellerClassChange, SellerReward
from app.infrastructure.persistence.models.system import Notification
from tests.test_sellers import signup

API = "/api/v1"
THIS = quarter_start(utcnow().date())
# Two quarters back: its 15 days of waiting are over whatever the day the tests run.
LAST = quarter_start(quarter_start(THIS - timedelta(1)) - timedelta(1))
NEXT = quarter_end(LAST) + timedelta(1)


class Race:
    def __init__(self, app, shop) -> None:
        self.services = app.extensions["container"]
        self.database = self.services.database
        self.shop = shop
        self.sellers: dict[str, int] = {}
        self.headers: dict[str, dict[str, str]] = {}
        self.orders = 0
        self.product = shop.product(shop.brand(), price="48.00")
        self.offer = shop.offer(self.product, shop.supplier(), cost="20.00")
        assert shop.publish(self.product).status_code == 204
        self.variant = shop.variant_id(self.product)

    def sell(self, name: str, count: int, each: str, items: int = 1, on: date = LAST) -> list[int]:
        """`count` paid orders of `each` dollars and `items` articles. Returns their numbers."""

        if name not in self.sellers:
            self.headers[name] = signup(self.shop.client, f"{name}@example.com")
            body = {"slug": name, "display_name": name.title()}
            path = f"{API}/account/seller"
            made = self.shop.client.post(path, json=body, headers=self.headers[name])
            assert made.status_code == 201
        made_orders = []
        with self.database.session() as session:
            seller = session.query(Seller).filter_by(slug=name).one()
            self.sellers[name] = seller.id
            customer = session.query(User).filter_by(email=f"{name}@example.com").one().customer
            for _ in range(count):
                self.orders += 1
                order = Order(
                    number=f"R-{self.orders}",
                    customer_id=customer.id,
                    status=OrderStatus.DELIVERED,
                    currency="CAD",
                    subtotal=D(each),
                    total=D(each) + 10,  # shipping never counts
                    shipping_address={},
                    idempotency_key=f"r-{self.orders}",
                    seller_id=seller.id,
                    paid_at=datetime.combine(on, time(12)),
                    items=[
                        OrderItem(
                            variant_id=self.variant,
                            offer_id=self.offer,
                            sku="S",
                            title="Silk Wig",
                            quantity=items,
                            unit_price=D(each) / items,
                            unit_cost=D("1.00"),
                            unit_shipping=D("0.00"),
                            cost_currency="CAD",
                        )
                    ],
                )
                session.add(order)
                session.flush()
                made_orders.append(order.id)
        return made_orders

    def refund(self, order_id: int, amount: str) -> None:
        with self.database.session() as session:
            payment = Payment(
                order_id=order_id,
                provider="stripe",
                provider_payment_id=f"cs-{order_id}",
                status=PaymentStatus.PARTIALLY_REFUNDED,
                amount=D("5000"),
                currency="CAD",
            )
            payment.refunds = [
                Refund(
                    idempotency_key=f"k-{order_id}",
                    amount=D(amount),
                    status=RefundStatus.SUCCEEDED,
                )
            ]
            session.add(payment)

    def review(self, day: date) -> int:
        return self.services.class_service.review(day)

    def moves(self, name: str) -> list[tuple[str, str]]:
        with self.database.session() as session:
            rows = session.query(SellerClassChange).filter_by(seller_id=self.sellers[name])
            return [(row.class_name, row.reason) for row in rows.order_by(SellerClassChange.id)]

    def call(self, method: str, path: str, body=None, name: str | None = None):
        headers = self.headers[name] if name else self.shop.headers
        return self.shop.client.open(f"{API}{path}", method=method, json=body, headers=headers)

    def award(self, name: str, period: date = LAST):
        body = {"seller_id": self.sellers[name], "period": period.isoformat()}
        return self.call("POST", "/admin/rewards", body)

    def mine(self, name: str) -> dict:
        return self.call("GET", "/account/seller", name=name).json

    def listed(self, name: str) -> dict:
        rows = self.call("GET", "/admin/sellers").json["items"]
        return next(row for row in rows if row["id"] == self.sellers[name])


@pytest.fixture
def race(app, shop) -> Race:
    return Race(app, shop)


def karim(race: Race) -> None:
    """45 + 9 + 2.40 = 56.40 $ in the Gold class."""

    race.sell("karim", 15, "60")
    race.sell("karim", 30, "70", on=LAST + timedelta(30))
    ids = race.sell("karim", 10, "100", items=3, on=LAST + timedelta(60))
    race.refund(ids[0], "100")  # 54 orders, 3 900 $, 72 articles


def test_the_dates_of_a_quarter():
    starts = [date(2028, month, 1) for month in (1, 4, 7, 10)]
    assert [quarter_start(date(2028, m, 28)) for m in (3, 4, 9, 12)] == starts
    assert [str(quarter_end(s))[5:] for s in starts] == ["03-31", "06-30", "09-30", "12-31"]
    assert [str(opens_on(s))[5:] for s in starts] == ["04-15", "07-15", "10-15", "01-15"]


@pytest.mark.parametrize(
    ("orders", "items", "revenue", "cash", "articles"),
    [
        (54, 69, "3900", "56.40", "94"),
        (20, 25, "1400", "21.00", "35"),
        (45, 50, "5000", "65.50", "109"),
        (45, 200, "5000", "80.50", "134"),
        (45, 900, "5000", "90.00", "150"),  # the class's largest gift
        (400, 400, "80000", "600.00", "1000"),
        (44, 44, "9000", "45.00", "75"),  # both minimums count: Silver, at its largest
    ],
)
def test_the_gift_grows_with_the_quarter(orders, items, revenue, cash, articles):
    gift = gift_for(DEFAULT, Results(orders, items, D(revenue)))
    assert gift and (str(gift.cash), str(gift.articles)) == (cash, articles)


def test_no_gift_in_the_first_class():
    assert gift_for(DEFAULT, Results(14, 200, D(9000))) is None


def test_a_commission_never_takes_more_than_a_third_of_what_is_left():
    cap = D("33.33")
    assert line_commission(D(100), D(40), D(3), D(10), cap) == D("10.00")
    assert line_commission(D(100), D(85), D(3), D(10), cap) == D("4.00")
    assert line_commission(D(100), D(120), D(3), D(10), cap) == D("0.00")
    assert line_commission(D(100), None, D(3), D(10), cap) == D("10.00")


def test_a_refund_takes_its_commission_back():
    parts = [OrderItem(commission_amount=D("6.00")), OrderItem(commission_amount=D("2.00"))]
    order = Order(subtotal=D(100), commission_amount=D("8.00"), items=parts)
    refund_commission(order, D(25))
    assert order.commission_amount == D("6.00")
    refund_commission(order, D(100))  # the total paid back so far, not one more refund
    assert order.commission_amount == D("0.00")
    old = Order(subtotal=D(100), commission_percent=D(10), commission_amount=D(10), items=[])
    old.items = [OrderItem(commission_amount=None)]
    refund_commission(old, D(50))
    assert old.commission_amount == D("5.00")


def test_up_as_soon_as_both_minimums_are_met_then_down_one_class_a_quarter(race):
    karim(race)
    assert race.review(LAST + timedelta(1)) == 1
    assert race.review(LAST + timedelta(1)) == 0  # running twice changes nothing
    race.review(LAST + timedelta(61))
    assert race.moves("karim") == [("Argent", "RISE"), ("Or", "RISE")]

    race.review(opens_on(LAST))  # the refund still leaves enough for Gold
    race.sell("karim", 3, "20", on=NEXT + timedelta(5))
    race.review(quarter_end(NEXT))
    assert len(race.moves("karim")) == 2  # kept until the next check
    race.review(opens_on(NEXT) - timedelta(1))
    assert len(race.moves("karim")) == 2
    assert race.review(opens_on(NEXT)) == 1  # one class, although the figures are Bronze
    assert race.moves("karim")[-1] == ("Argent", "DROP")
    assert race.review(opens_on(NEXT) + timedelta(1)) == 0  # judged once


def test_a_rise_undone_by_refunds_is_corrected_at_the_next_check(race):
    ids = race.sell("ana", 15, "60")
    race.review(LAST + timedelta(1))
    race.refund(ids[0], "60")
    race.review(LAST + timedelta(2))
    assert race.moves("ana") == [("Argent", "RISE")]
    race.review(opens_on(LAST))
    assert race.moves("ana")[-1] == ("Bronze", "DROP")


def test_a_class_reached_after_the_quarter_is_not_judged_on_it(race):
    race.sell("ana", 15, "60", on=NEXT)
    race.review(NEXT + timedelta(1))
    assert race.review(opens_on(LAST)) == 0
    assert race.moves("ana") == [("Argent", "RISE")]


def test_the_high_classes_take_one_quarter_each(race):
    race.sell("ana", 400, "100")
    race.review(LAST + timedelta(1))
    assert race.moves("ana") == [("Or", "RISE")]
    race.sell("ana", 400, "100", on=NEXT)
    race.review(NEXT)
    race.review(NEXT + timedelta(1))
    assert [name for name, _ in race.moves("ana")] == ["Or", "Platine"]


def test_too_many_refunds_hold_the_seller_back_and_tell_the_shop(race):
    ids = race.sell("ana", 20, "100", on=THIS)
    for order_id in ids[:4]:
        race.refund(order_id, "10")
    race.sell("bea", 1, "10", on=THIS)
    assert race.listed("ana")["blocked"] is False  # 20 % exactly
    race.refund(ids[4], "10")
    assert race.review(utcnow().date()) == 0
    row = race.listed("ana")
    assert row["blocked"] is True and (row["paid"], row["refunded"]) == (20, 5)
    assert race.listed("bea")["blocked"] is False
    race.refund(race.sell("bea", 1, "10", on=THIS)[0], "10")
    assert race.listed("bea")["blocked"] is False  # one out of two says nothing yet
    assert race.mine("ana")["standing"]["refund_blocked"] is True


def test_a_class_set_by_hand_holds_until_the_next_quarter(race):
    race.sell("ana", 15, "60", on=THIS)
    today = utcnow().date()
    race.review(today)
    path = f"/admin/sellers/{race.sellers['ana']}/class"
    body = {"class_key": 1, "note": "Commandes entre amis"}
    assert race.call("PUT", path, body, name="ana").status_code == 403
    assert race.call("PUT", path, body | {"class_key": 99}).json["code"] == "unknown_class"
    assert race.call("PUT", path, {"class_key": 1, "note": ""}).status_code == 422
    assert race.call("PUT", path, body).status_code == 204
    assert race.review(today) == 0
    row = race.listed("ana")
    assert row["class_name"] == "Bronze" and row["changes"][0]["note"] == "Commandes entre amis"
    assert "entre amis" not in str(race.mine("ana"))  # between the shop and its notes


def test_the_seller_follows_the_quarter(race):
    race.sell("ana", 13, "60", on=THIS)
    standing = race.mine("ana")["standing"]
    assert standing["class_name"] == "Bronze" and standing["keep"] is None
    assert standing["next"]["class_name_en"] == "Silver" and standing["gift"] is None
    assert (standing["next"]["orders_left"], standing["next"]["revenue_left"]) == (2, "120.00")
    race.sell("ana", 5, "60", on=THIS)
    race.review(utcnow().date())
    standing = race.mine("ana")["standing"]
    assert standing["class_name"] == "Argent" and standing["keep"]["orders_left"] == 0
    assert standing["gift"]["cash"] == "17.10"  # 15 + 1 % of 180 $ + 3 articles
    assert "left" not in standing  # what the shop earns stays with the shop


def test_what_a_seller_leaves_the_shop(race):
    (order_id,) = race.sell("ana", 1, "100")
    expected = D(110) - 1 - (D("3.19") + D("0.30"))  # total, supplier, payment fees
    today = utcnow().date()
    assert (today - LAST).days < 365
    assert race.listed("ana")["left"] == f"{expected:.2f}"
    race.refund(order_id, "40")
    assert race.listed("ana")["left"] == f"{expected - 40:.2f}"


def test_a_gift_is_taken_off_what_the_seller_leaves(race):
    karim(race)
    before = D(race.listed("karim")["left"])
    mine = f"/account/seller/rewards/{race.award('karim').json['id']}"
    assert before - D(race.listed("karim")["left"]) == D("56.70")  # the cash, until the choice
    race.call("POST", mine, {"variant_ids": [race.variant]}, name="karim")
    with race.database.session() as session:
        (reward,) = session.query(SellerReward)
        cost = D(reward.picks[0]["cost"])
        assert D(20) <= cost < D(48)  # the supplier's price, not the shop's
        reward_id = reward.id
    assert before - D(race.listed("karim")["left"]) == D("28.20") + cost
    assert "cost" not in str(race.mine("karim")["rewards"])
    with race.database.session() as session:
        session.get(SellerReward, reward_id).created_at = utcnow() - timedelta(366)
    assert D(race.listed("karim")["left"]) == before


def test_the_warning_is_sent_once_a_month_before_the_end(race):
    karim(race)
    race.review(LAST + timedelta(61))
    race.sell("karim", 44, "100", on=NEXT)
    early = quarter_end(NEXT) - timedelta(31)
    race.review(early)
    with race.database.session() as session:
        assert session.query(Notification).filter_by(kind="seller.risk").count() == 0
    for day in (1, 2):
        race.review(early + timedelta(day))
    sent = []
    service = race.services.notification_service
    service._send = lambda *mail: sent.append(mail)
    service.send_pending()
    ((to, subject, text),) = [mail for mail in sent if "classe" in mail[1]]
    assert to == "karim@example.com" and "seller class" in subject
    assert "il vous manque 1 commande avant le" in text and "you need 1 more order by" in text
    assert "Argent" in text and "Silver" in text


def test_a_gift_is_agreed_then_chosen_in_articles_and_cash(race):
    karim(race)
    race.sell("bea", 14, "100")
    page = race.call("GET", f"/admin/rewards?period={LAST}").json
    (due,) = page["due"]
    assert (due["class_name"], due["orders"], due["items"]) == ("Or", 54, 72)
    assert (due["revenue"], due["cash"], due["articles"]) == ("3900.00", "56.70", "95")

    assert race.award("bea").json["code"] == "reward_not_eligible"
    assert race.award("karim", THIS).json["code"] == "reward_not_open"
    assert race.award("karim", LAST + timedelta(1)).status_code == 422
    made = race.award("karim")
    assert made.status_code == 201
    assert race.award("karim").json["code"] == "reward_exists"
    assert race.call("GET", f"/admin/rewards?period={LAST}").json["due"] == []

    mine, admin = f"/account/seller/rewards/{made.json['id']}", f"/admin/rewards/{made.json['id']}"
    assert race.call("PATCH", admin, {"delivered": True}).json["code"] == "reward_waiting"
    assert race.call("GET", mine, name="bea").status_code == 404
    assert race.call("POST", mine, {"variant_ids": []}, name="bea").status_code == 404
    offered = race.call("GET", mine, name="karim").json["items"]
    assert [(row["variant_id"], row["price"]) for row in offered] == [(race.variant, "48.00")]
    assert "cost" not in str(offered)
    twice = {"variant_ids": [race.variant] * 2}
    assert race.call("POST", mine, twice, name="karim").status_code == 422
    unknown = race.call("POST", mine, {"variant_ids": [999]}, name="karim")
    assert unknown.json["code"] == "reward_article"
    assert race.call("POST", mine, {"variant_ids": [race.variant]}, name="karim").status_code == 204
    again = race.call("POST", mine, {"variant_ids": []}, name="karim")
    assert again.json["code"] == "reward_chosen"

    (reward,) = race.mine("karim")["rewards"]
    assert reward["cash_due"] == "28.20"  # (95 - 48) x 60 %
    assert [pick["title"] for pick in reward["picks"]] == ["Silk Wig"]
    assert race.call("PATCH", admin, {"delivered": True}).status_code == 204
    assert race.call("DELETE", admin).json["code"] == "reward_delivered"
    assert race.call("PATCH", admin, {"delivered": False}).status_code == 204
    assert race.call("DELETE", admin).status_code == 204
    assert race.mine("karim")["rewards"] == []


def test_an_article_that_costs_more_than_the_cash_is_not_offered(race):
    karim(race)
    path = f"/account/seller/rewards/{race.award('karim').json['id']}"
    with race.database.session() as session:
        from app.infrastructure.persistence.models.suppliers import SupplierOffer

        session.get(SupplierOffer, race.offer).cost = D("28.81")  # over 60 % of 48 $
    assert race.call("GET", path, name="karim").json["items"] == []
    refused = race.call("POST", path, {"variant_ids": [race.variant]}, name="karim")
    assert refused.json["code"] == "reward_article"


def test_without_a_choice_the_gift_goes_to_cash(race):
    karim(race)
    reward_id = race.award("karim").json["id"]
    with race.database.session() as session:
        limit = session.get(SellerReward, reward_id).choose_by
    assert limit == utcnow().date() + timedelta(30)
    service = race.services.reward_service
    assert service.settle_expired(limit) == 0
    assert service.settle_expired(limit + timedelta(1)) == 1
    (reward,) = race.mine("karim")["rewards"]
    assert reward["cash_due"] == "56.70" and reward["picks"] == []


def test_the_winner_is_told_in_both_languages(race):
    karim(race)
    assert race.award("karim").status_code == 201
    sent = []
    service = race.services.notification_service
    service._send = lambda *mail: sent.append(mail)
    service.send_pending()
    to, subject, text = next(mail for mail in sent if "cadeau" in mail[1])
    assert to == "karim@example.com" and "gift" in subject
    assert "56,70 $" in text and "$56.70" in text and "95 $" in text and "$95" in text
    assert "classe Or" in text and "Gold class" in text and "/en/vendeur" in text


def test_the_rules_change_from_the_next_quarter(race):
    race.sell("ana", 15, "60")
    race.review(LAST + timedelta(1))
    url = "/admin/seller-classes"
    page = race.call("GET", url).json
    assert page["upcoming"] is None and sum(page["sellers"]) == 1 and page["sellers"][1] == 1
    rules = page["current"]

    def broken(**change):
        return race.call("PUT", url, rules | change).status_code

    classes = rules["classes"]
    assert broken(classes=classes[1:]) == 422  # nobody could start
    assert broken(classes=classes[:2] + [classes[2] | {"orders": 10}]) == 422
    assert broken(classes=classes[:2] + [classes[2] | {"commission": "1"}]) == 422
    assert broken(classes=classes[:2] + [classes[2] | {"gift_max": "1"}]) == 422
    assert broken(article_share="0") == 422
    assert broken(classes=[*classes, classes[-1] | {"orders": 900, "revenue": "90000"}]) == 422
    assert race.call("PUT", url, rules, name="ana").status_code == 403

    top = classes[-1] | {"key": None, "name": "Star", "orders": 900, "revenue": "90000"}
    kept = [classes[0], *classes[2:], top | {"commission": "15"}]
    assert race.call("PUT", url, rules | {"classes": kept}).status_code == 204
    page = race.call("GET", url).json
    assert page["current"] == rules
    assert page["upcoming"]["classes"][-1]["key"] == 7
    assert page["upcoming_on"] == (quarter_end(THIS) + timedelta(1)).isoformat()
    public = race.shop.client.get(f"{API}/seller-classes").json
    assert len(public["classes"]) == 6 and public["upcoming"]["highest"] == "15"

    # Prices must already hold for the rate that is coming.
    sales = race.call("GET", "/admin/articles").json
    assert D(sales["commission_percent"]) == 15
    # A seller of a deleted class falls in the closest one that asks no more.
    later = quarter_end(THIS) + timedelta(1)
    with race.services.class_service._uow() as uow:
        from app.application.services.seller_program import class_of

        assert class_of(uow, race.sellers["ana"], later).name == "Bronze"


def test_payouts_lower_what_a_seller_is_owed(race):
    karim(race)
    race.sell("bea", 1, "100")
    with race.database.session() as session:
        for order in session.query(Order).filter_by(seller_id=race.sellers["karim"]):
            order.commission_amount = D("2.00")
    reward_id = race.award("karim").json["id"]
    race.call("POST", f"/account/seller/rewards/{reward_id}", {"variant_ids": []}, name="karim")

    (row,) = [
        r for r in race.call("GET", "/admin/payouts").json["items"] if r["email"][:5] == "karim"
    ]
    (owed,) = row["earnings"]
    assert (owed["commission"], owed["gifts"], owed["left"]) == ("110.00", "56.70", "166.70")

    path = f"/admin/sellers/{race.sellers['karim']}/payouts"
    today = utcnow().date().isoformat()
    body = {"amount": "150.00", "currency": "CAD", "paid_on": today, "reference": "Virement 12"}
    assert race.call("POST", path, body, name="karim").status_code == 403
    assert race.call("POST", path, body | {"amount": "0"}).status_code == 422
    assert race.call("POST", path, body | {"paid_on": "2999-01-01"}).status_code == 422
    assert race.call("POST", path, body | {"currency": "USD"}).json["code"] == "payout_too_large"
    made = race.call("POST", path, body)
    assert made.status_code == 201
    assert race.call("POST", path, body).json["code"] == "payout_too_large"  # sent twice

    mine = race.mine("karim")
    assert (mine["earnings"][0]["paid"], mine["earnings"][0]["left"]) == ("150.00", "16.70")
    assert mine["payouts"][0]["reference"] == "Virement 12"
    assert race.mine("bea")["payouts"] == []
    # Its money left with the payment.
    assert race.call("DELETE", f"/admin/rewards/{reward_id}").json["code"] == "reward_paid"

    assert race.call("DELETE", f"/admin/payouts/{made.json['id']}").status_code == 204
    assert race.mine("karim")["earnings"][0]["left"] == "166.70"
    assert race.call("DELETE", f"/admin/rewards/{reward_id}").status_code == 204


def test_gifts_are_a_cost_in_the_statistics(race):
    karim(race)
    url = f"/admin/stats?start={utcnow().date()}"
    before = race.call("GET", url).json["summary"]
    assert race.award("karim").status_code == 201
    after = race.call("GET", url).json["summary"]
    assert (before["gifts"], after["gifts"]) == ("0.00", "56.70")
    assert D(before["margin_after_costs"]) - D(after["margin_after_costs"]) == D("56.70")
    (row,) = race.call("GET", url).json["sellers"]  # offered now, for last quarter's sales
    assert (row["orders"], row["commission"], row["gifts"]) == (0, "0.00", "56.70")


def test_administrators_are_told_each_morning_what_waits(race):
    service, mails = race.services.todo_service, []
    assert service.remind() == 0  # nothing waits
    race.services.notification_service._send = lambda *mail: mails.append(mail)
    for order_id in race.sell("ana", 20, "100", on=THIS)[:5]:
        race.refund(order_id, "10")
    with race.database.session() as session:
        session.query(Order).first().status = OrderStatus.REQUIRES_ATTENTION
    today = utcnow().date()
    assert service.remind(today) == 1
    assert service.remind(today) == 0  # once a day
    race.services.notification_service.send_pending()
    ((to, subject, text),) = [m for m in mails if m[1].startswith("À traiter")]
    assert to == "admin@example.com" and "2 points" in subject
    assert "1 commande payée à vérifier" in text and "/admin/vendeurs" in text
    assert service.remind(today + timedelta(1)) == 1
