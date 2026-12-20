"""Validated inputs for accounts, cart, sales and user administration."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, SecretStr, field_validator, model_validator

from app.application.dto.catalog import Country, Currency, Input

MAX_LINE_QUANTITY = 20


class StatsQuery(BaseModel):
    """Dashboard period; both days included. Default: the last 30 days."""

    start: date | None = None
    end: date | None = None
    currency: Currency = "CAD"

    @model_validator(mode="after")
    def ordered(self) -> "StatsQuery":
        today = datetime.now(UTC).date()
        self.end = min(self.end or today, today)
        self.start = self.start or self.end - timedelta(days=29)
        if self.start > self.end:
            raise ValueError("start must be on or before end")
        if (self.end - self.start).days > 3 * 366:
            raise ValueError("the period is limited to three years")
        return self


class ProfileUpdate(Input):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=40)
    preferred_currency: Currency = "CAD"


class PasswordChange(Input):
    # No whitespace stripping surprises: SecretStr values are taken as sent.
    current_password: SecretStr = Field(max_length=128)
    new_password: SecretStr = Field(min_length=12, max_length=128)


class CartItemInput(Input):
    variant_id: int = Field(ge=1)
    quantity: int = Field(default=1, ge=1, le=MAX_LINE_QUANTITY)


class CartBatchInput(Input):
    """Several pieces at once, e.g. a look: all are added or none."""

    variant_ids: list[int] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def _distinct(self) -> "CartBatchInput":
        if len(set(self.variant_ids)) != len(self.variant_ids) or min(self.variant_ids) < 1:
            raise ValueError("each variant is listed once")
        return self


class CartQuantityInput(Input):
    quantity: int = Field(ge=0, le=MAX_LINE_QUANTITY)


class AccountDeletion(Input):
    password: SecretStr = Field(max_length=128)
    code: str = Field(default="", max_length=10)  # with two-step sign-in


class VisitInput(Input):
    """A page seen on the storefront, without its query string."""

    path: str = Field(pattern=r"^/[^?#]*$", max_length=200)
    referrer: str = Field(default="", max_length=100)
    language: Literal["fr", "en"] = "fr"


class AddressInput(Input):
    name: str = Field(min_length=2, max_length=150)
    line1: str = Field(min_length=3, max_length=200)
    line2: str = Field(default="", max_length=200)
    city: str = Field(min_length=1, max_length=100)
    region: str = Field(min_length=2, max_length=60)
    postal_code: str = Field(min_length=3, max_length=20)
    country: Country
    phone: str = Field(default="", max_length=40)


class CheckoutInput(AddressInput):
    """Where to ship, in which currency, and a key that makes a double submit harmless."""

    currency: Currency
    # The customer's language, for the payment page and the names kept on the order.
    language: Literal["fr", "en"] = "fr"
    save_address: bool = False
    request_key: str = Field(min_length=8, max_length=80)
    seller_slug: str | None = Field(default=None, max_length=40)

    def address(self) -> dict[str, str]:
        return self.model_dump(include=set(AddressInput.model_fields))


class SaleInput(Input):
    """A percentage off the regular price: the sale price is worked out per article."""

    percent: Decimal = Field(gt=0, lt=100, max_digits=5, decimal_places=2)
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @field_validator("starts_at", "ends_at")
    @classmethod
    def to_naive_utc(cls, value: datetime | None) -> datetime | None:
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)

    @model_validator(mode="after")
    def window_is_ordered(self) -> "SaleInput":
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


# Every article (all), a category with its sub-categories (a family is a top category), a brand
# or a product type.
SaleTarget = Annotated[str, Field(pattern=r"^(all|category:\d+|brand:\d+|type:[A-Z_]+)$")]


class GroupSaleInput(SaleInput):
    target: SaleTarget


class GroupClearInput(Input):
    target: SaleTarget


class UserUpdate(Input):
    is_active: bool | None = None
    roles: list[str] | None = Field(default=None, max_length=10)


class SellerRegistration(Input):
    # A DNS label: lower-case letters, digits and inner hyphens.
    slug: str = Field(min_length=3, max_length=40, pattern=r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])$")
    display_name: str = Field(min_length=2, max_length=100)


class SellerUpdate(Input):
    is_active: bool


class CommissionInput(Input):
    percent: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)


RewardBasis = Literal["SALES", "REVENUE"]


def _first_day(day: date) -> date:
    if day.day != 1 or day.month % 3 != 1 or day.year < 2020 or day > datetime.now(UTC).date():
        raise ValueError("period must be the first day of a past or current quarter")
    return day


Quarter = Annotated[date, AfterValidator(_first_day)]


class RewardQuery(BaseModel):
    period: Quarter | None = None
    basis: RewardBasis = "SALES"


class RewardInput(Input):
    seller_id: int = Field(gt=0)
    period: Quarter
    basis: RewardBasis
    product_id: int = Field(gt=0)


class RewardUpdate(Input):
    delivered: bool


PaymentMethod = Literal["card", "klarna", "afterpay_clearpay", "affirm"]


class StoreSettingsInput(Input):
    """The dashboard's shop settings; percentages as typed (2.9 for 2.9 %)."""

    payment_fee_percent: Decimal = Field(ge=0, lt=20, max_digits=5, decimal_places=2)
    payment_fee_fixed: Decimal = Field(ge=0, le=10, max_digits=5, decimal_places=2)
    min_margin_percent: Decimal = Field(ge=0, lt=90, max_digits=5, decimal_places=2)
    shipping_flat_cad: Decimal = Field(ge=0, le=1000, max_digits=7, decimal_places=2)
    shipping_flat_usd: Decimal = Field(ge=0, le=1000, max_digits=7, decimal_places=2)
    automatic_tax: bool
    exchange_rate_source: Literal["manual", "bank_of_canada"]
    payment_methods: list[PaymentMethod] = Field(min_length=1, max_length=4)

    @field_validator("payment_methods")
    @classmethod
    def _once_each(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class UserQuery(BaseModel):
    q: str | None = Field(default=None, max_length=100)
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=50, ge=1, le=100)
