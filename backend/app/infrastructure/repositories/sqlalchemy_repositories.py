"""SQLAlchemy implementations of the persistence contracts."""

from collections.abc import Callable, Collection, Generator
from contextlib import AbstractContextManager, contextmanager
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import ColumnElement, Select, and_, case, delete, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session, aliased, joinedload, selectinload

from app.application.dto.catalog import ProductFilters
from app.application.interfaces.unit_of_work import (
    BrandRepository,
    CartRepository,
    CatalogRepository,
    RateRepository,
    SellerRepository,
    StatsRepository,
    UnitOfWork,
    UserRepository,
)
from app.core.database.database import Database
from app.domain.services.english import category_known, option_en
from app.domain.services.text_search import matches, terms
from app.domain.value_objects.statuses import (
    FashionAudience,
    FashionMaterial,
    OrderStatus,
    ProductStatus,
    ProductType,
    RefundStatus,
    ReturnStatus,
    SupplierOrderStatus,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import (
    Brand,
    BrandAuthorization,
    Category,
    FashionProfile,
    FragranceProfile,
    Product,
    ProductImage,
    ProductVariant,
)
from app.infrastructure.persistence.models.commerce import Cart, ExchangeRate, Order, OrderItem
from app.infrastructure.persistence.models.fulfillment import ReturnRequest, SupplierOrder
from app.infrastructure.persistence.models.identity import (
    AccountToken,
    Customer,
    RevokedToken,
    Role,
    User,
)
from app.infrastructure.persistence.models.payments import Payment, Refund
from app.infrastructure.persistence.models.sellers import Seller
from app.infrastructure.persistence.models.suppliers import (
    Supplier,
    SupplierOffer,
    SupplierProduct,
)
from app.infrastructure.persistence.models.system import Visit


def _sale_active() -> ColumnElement[bool]:
    """SQL counterpart of domain.services.sale.is_on_sale."""

    now = utcnow()
    return and_(
        ProductVariant.sale_price.is_not(None),
        ProductVariant.sale_price < ProductVariant.price,
        or_(ProductVariant.sale_starts_at.is_(None), ProductVariant.sale_starts_at <= now),
        or_(ProductVariant.sale_ends_at.is_(None), ProductVariant.sale_ends_at > now),
    )


def _shown_price(
    filters: ProductFilters, sale_active: ColumnElement[bool]
) -> ColumnElement[Decimal]:
    """SQL counterpart of price_view.price_in: the price in the shopper's currency, or NULL."""

    price, other = ProductVariant.price, ProductVariant.other_price
    own = case((sale_active, ProductVariant.sale_price), else_=price)
    fixed = case((sale_active, other * ProductVariant.sale_price / price), else_=other)
    rates = [(ProductVariant.currency == code, own * r) for code, r in filters.rates if r]
    return func.round(
        case(
            (ProductVariant.currency == filters.currency, own), (other.is_not(None), fixed), *rates
        ),
        2,
    )


def _category_tree(slug: str) -> Select[tuple[int]]:
    """A category and its descendants, down to the two levels the catalog uses."""

    root = select(Category.id).where(Category.slug == slug)
    children = select(Category.id).where(Category.parent_id.in_(root))
    grandchildren = select(Category.id).where(Category.parent_id.in_(children))
    return select(Category.id).where(
        or_(Category.id.in_(root), Category.id.in_(children), Category.id.in_(grandchildren))
    )


# Where the team files items for each gender, for records that do not state it.
GENDER_CATEGORIES = {
    FashionAudience.WOMEN: ("mode-femme", "chaussures-femme"),
    FashionAudience.MEN: ("mode-homme", "chaussures-homme"),
    FashionAudience.UNISEX: ("mode-unisexe",),
    FashionAudience.GIRLS: ("mode-enfant-fille",),
    FashionAudience.BOYS: ("mode-enfant-garcon",),
    FashionAudience.BABY: ("mode-enfant-bebe",),
}


def _english(text: str | None, typed: dict[str, str] | None, note: bool = False) -> str | None:
    """The translation typed by the team, else the usual one."""

    return ((typed or {}).get(text) or option_en(text, note)) if text else None


def _for_gender(gender: FashionAudience) -> ColumnElement[bool]:
    """Stated for this gender, or stated for none and filed under one of its categories."""

    filed = or_(*(Product.category_id.in_(_category_tree(s)) for s in GENDER_CATEGORIES[gender]))
    unstated = ~Product.fashion.has(FashionProfile.audience.is_not(None))
    return or_(Product.fashion.has(FashionProfile.audience == gender), and_(unstated, filed))


class SqlUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: int) -> User | None:
        return self._session.scalar(
            select(User).where(User.id == user_id, User.deleted_at.is_(None))
        )

    def by_email(self, email: str) -> User | None:
        return self._session.scalar(
            select(User).where(User.email == email, User.deleted_at.is_(None))
        )

    def role(self, name: str) -> Role | None:
        return self._session.scalar(select(Role).where(Role.name == name))

    def roles(self) -> list[Role]:
        return list(self._session.scalars(select(Role).order_by(Role.name)))

    def with_role(self, name: str) -> list[User]:
        return list(
            self._session.scalars(
                select(User).where(
                    User.roles.any(Role.name == name),
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                )
            )
        )

    def search(self, term: str | None, page: int, size: int) -> tuple[list[User], int]:
        query = select(User).where(User.deleted_at.is_(None))
        if term:
            query = query.where(User.email.contains(term.lower(), autoescape=True))
        total = self._session.scalar(select(func.count()).select_from(query.subquery()))
        rows = query.order_by(User.email).offset((page - 1) * size).limit(size)
        return list(self._session.scalars(rows)), total or 0

    def is_token_revoked(self, jti: str) -> bool:
        return (
            self._session.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti)) is not None
        )

    def revoke_token(self, jti: str, user_id: int, expires_at: datetime) -> None:
        self._session.add(RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at))

    def purge_expired(self, now: datetime) -> int:
        revoked = self._session.execute(delete(RevokedToken).where(RevokedToken.expires_at < now))
        links = self._session.execute(delete(AccountToken).where(AccountToken.expires_at < now))
        # Visit counts too: 400 days are enough to compare a month with the same one a year ago.
        visits = self._session.execute(
            delete(Visit).where(Visit.day < (now - timedelta(days=400)).date())
        )
        return sum(int(r.rowcount or 0) for r in (revoked, links, visits))


class SqlCatalogRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def product(self, product_id: int) -> Product | None:
        return self._session.scalar(
            select(Product).where(Product.id == product_id, Product.deleted_at.is_(None))
        )

    def published_by_slug(self, slug: str) -> Product | None:
        return self._session.scalar(self._published().where(Product.slug == slug))

    def published_by_brand(self, brand_id: int) -> list[Product]:
        return list(self._session.scalars(self._published().where(Product.brand_id == brand_id)))

    def all_published(self) -> list[Product]:
        return list(self._session.scalars(self._published()))

    def search_published(self, filters: ProductFilters) -> tuple[list[Product], int]:
        query = self._published()
        in_title: list[int] = []
        if filters.query:
            found, in_title = self._text_matches(filters.query)
            query = query.where(Product.id.in_(found))
        if filters.brand:
            query = query.where(Product.brand.has(Brand.slug == filters.brand))
        if filters.category:
            query = query.where(Product.category_id.in_(_category_tree(filters.category)))
        if filters.product_type:
            query = query.where(Product.product_type == filters.product_type)
        if filters.scented():
            query = query.where(Product.id.in_(self._scent_matches(filters)))
        if filters.gender:
            query = query.where(_for_gender(filters.gender))
        if filters.material:
            query = query.where(Product.id.in_(self._material_matches(filters.material)))

        sale_active = _sale_active()
        shown = _shown_price(filters, sale_active)
        variant_conditions: list[ColumnElement[bool]] = []
        if filters.on_sale:
            variant_conditions.append(sale_active)
        if filters.texture:
            variant_conditions.append(ProductVariant.texture == filters.texture)
        if filters.length_inches is not None:
            variant_conditions.append(ProductVariant.length_inches == filters.length_inches)
        if filters.volume_ml is not None:
            variant_conditions.append(ProductVariant.volume_ml == filters.volume_ml)
        if filters.size or filters.color:
            variant_conditions.append(ProductVariant.id.in_(self._model_matches(filters)))
        # A price without a rate into the shopper's currency is NULL: in no range.
        if filters.min_price is not None:
            variant_conditions.append(shown >= filters.min_price)
        if filters.max_price is not None:
            variant_conditions.append(shown <= filters.max_price)
        if variant_conditions:
            query = query.where(
                Product.variants.any(and_(ProductVariant.is_active, *variant_conditions))
            )

        total = self._session.scalar(select(func.count()).select_from(query.subquery())) or 0
        if filters.sort in ("price_asc", "price_desc"):
            # The price shown on the product card: that of its first model.
            price = (
                select(func.coalesce(shown, ProductVariant.price))
                .where(
                    ProductVariant.product_id == Product.id,
                    ProductVariant.is_active,
                    ProductVariant.deleted_at.is_(None),
                )
                .order_by(ProductVariant.id)
                .limit(1)
                .scalar_subquery()
            )
            query = query.order_by(price.asc() if filters.sort == "price_asc" else price.desc())
        elif filters.sort == "popular":
            # Units bought in paid orders that were not cancelled or refunded.
            sold = (
                select(func.coalesce(func.sum(OrderItem.quantity), 0))
                .join(ProductVariant, ProductVariant.id == OrderItem.variant_id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(
                    ProductVariant.product_id == Product.id,
                    Order.paid_at.is_not(None),
                    Order.status.not_in((OrderStatus.CANCELLED, OrderStatus.REFUNDED)),
                )
                .scalar_subquery()
            )
            query = query.order_by(sold.desc())
        elif in_title and filters.sort is None:
            query = query.order_by(case((Product.id.in_(in_title), 0), else_=1))
        page = query.order_by(Product.published_at.desc(), Product.id.desc())
        page = page.offset((filters.page - 1) * filters.page_size).limit(filters.page_size)
        return list(self._session.scalars(page)), total

    def _scent_matches(self, filters: ProductFilters) -> list[int]:
        """Perfumes whose record states every wanted fact."""

        # shortcut: reads every perfume record, move to SQL beyond ~5,000 perfumes
        facts = {
            "audience": filters.audience,
            "family": filters.family,
            "concentration": filters.concentration,
            "intensity": filters.intensity,
        }
        note = terms(filters.note) if filters.note else None
        typed_en: dict[int, dict[str, str] | None] = {}
        if note is not None:
            rows = self._session.execute(select(Product.id, Product.texts_en))
            typed_en = {product_id: texts for product_id, texts in rows}
        found = []
        for profile in self._session.scalars(select(FragranceProfile)):
            if any(want and getattr(profile, name) != want for name, want in facts.items()):
                continue
            if filters.occasion and filters.occasion not in profile.occasions:
                continue
            if filters.season and filters.season not in profile.seasons:
                continue
            if note is not None:
                notes = profile.top_notes + profile.heart_notes + profile.base_notes
                typed = typed_en.get(profile.product_id)
                if not matches(note, *notes, *(_english(n, typed, True) for n in notes)):
                    continue
            found.append(profile.product_id)
        return found

    def _model_matches(self, filters: ProductFilters) -> list[int]:
        """Models of this size and colour, typed in French or in English."""

        # shortcut: reads every published model, move to SQL beyond ~20,000 models
        color = terms(filters.color) if filters.color else None
        wanted_size = (filters.size or "").lower()
        rows = self._session.execute(
            select(
                ProductVariant.id,
                ProductVariant.color,
                ProductVariant.attributes["size"].as_string(),
                Product.texts_en,
            )
            .join(Product, ProductVariant.product_id == Product.id)
            .where(ProductVariant.is_active, Product.status == ProductStatus.PUBLISHED)
        )
        found = []
        for variant_id, own_color, size, typed in rows:
            if wanted_size and wanted_size not in (
                (size or "").lower(),
                (_english(size, typed) or "").lower(),
            ):
                continue
            # Start of a word: shoppers type "rouge" for "Rouge cerise".
            if color is not None and not matches(color, own_color, _english(own_color, typed)):
                continue
            found.append(variant_id)
        return found

    def _material_matches(self, material: FashionMaterial) -> list[int]:
        """Items whose stated composition names this material, in any part."""

        # shortcut: reads every fashion record, move to SQL beyond ~5,000 items
        return [
            profile.product_id
            for profile in self._session.scalars(select(FashionProfile))
            if any(line.get("material") == material for line in profile.composition)
        ]

    def _text_matches(self, query: str) -> tuple[list[int], list[int]]:
        """Products matching every word, and those whose title alone does."""

        # shortcut: reads the text of every published product, use a full-text index beyond ~5,000
        wanted = terms(query)
        models: dict[int, list[str]] = {}
        for product_id, *texts in self._session.execute(
            select(
                ProductVariant.product_id,
                ProductVariant.name,
                ProductVariant.texture,
                ProductVariant.color,
                ProductVariant.sku,  # a shopper may type the code from a label or a receipt
                ProductVariant.gtin,
            ).where(ProductVariant.is_active, ProductVariant.deleted_at.is_(None))
        ):
            models.setdefault(product_id, []).extend(t for t in texts if t)
        notes = {
            profile.product_id: profile.top_notes + profile.heart_notes + profile.base_notes
            for profile in self._session.scalars(select(FragranceProfile))
        }
        # A necklace filed under Jewelry > Steel > Necklaces answers to the three names.
        parent, grandparent = aliased(Category), aliased(Category)
        rows = self._session.execute(
            select(
                Product.id,
                Product.title,
                Product.title_en,
                Product.texts_en,
                Category.name_en,
                Category.name,
                parent.name_en,
                parent.name,
                grandparent.name_en,
                grandparent.name,
                Product.description,
                Product.description_en,
                Brand.name,
            )
            .join(Brand, Product.brand_id == Brand.id)
            .join(Category, Product.category_id == Category.id)
            .outerjoin(parent, Category.parent_id == parent.id)
            .outerjoin(grandparent, parent.parent_id == grandparent.id)
            .where(Product.status == ProductStatus.PUBLISHED, Product.deleted_at.is_(None))
        )
        found, in_title = [], []
        for product_id, title, title_en, typed, *categories, about, about_en, brand in rows:
            if matches(wanted, title) or matches(wanted, title_en):
                in_title.append(product_id)
                found.append(product_id)
                continue
            options, scents = models.get(product_id, []), notes.get(product_id, [])
            texts = [about, about_en, brand, *categories, *options, *scents]
            texts += [category_known(name) for name in categories if name]
            texts += (typed or {}).values()
            texts += [option_en(text) for text in options]
            texts += [option_en(text, note=True) for text in scents]
            if matches(wanted, title, title_en, *texts):
                found.append(product_id)
        return found, in_title

    def published_by_ids(self, ids: list[int]) -> list[Product]:
        return list(self._session.scalars(self._published().where(Product.id.in_(ids))))

    def published_by_code(self, codes: set[str]) -> list[Product]:
        """Products with an active model whose barcode or SKU is one of these codes."""

        model = ProductVariant.is_active & ProductVariant.deleted_at.is_(None)
        code = ProductVariant.gtin.in_(codes) | ProductVariant.sku.in_(codes)
        query = self._published().where(Product.variants.any(model & code))
        return list(self._session.scalars(query))

    def published_image_vectors(self) -> list[tuple[int, bytes]]:
        rows = self._session.execute(
            select(ProductImage.product_id, ProductImage.vector)
            .join(Product, ProductImage.product_id == Product.id)
            .where(
                Product.status == ProductStatus.PUBLISHED,
                Product.deleted_at.is_(None),
                ProductImage.vector.is_not(None),
            )
        )
        return [(product_id, vector) for product_id, vector in rows if vector]

    def images_without_vector(self) -> list[tuple[int, str]]:
        rows = self._session.execute(
            select(ProductImage.id, ProductImage.url)
            .where(ProductImage.kind == "IMAGE", ProductImage.vector.is_(None))
            .order_by(ProductImage.id)
        )
        return [(image_id, url) for image_id, url in rows]

    def active_offers(self, variant_id: int) -> list[SupplierOffer]:
        query = (
            select(SupplierOffer)
            .join(SupplierProduct, SupplierOffer.supplier_product_id == SupplierProduct.id)
            .join(Supplier, SupplierProduct.supplier_id == Supplier.id)
            .where(
                SupplierOffer.variant_id == variant_id,
                SupplierOffer.is_active,
                Supplier.is_active,
                Supplier.deleted_at.is_(None),
            )
        )
        return list(self._session.scalars(query))

    @staticmethod
    def _published() -> Select[tuple[Product]]:
        return select(Product).where(
            Product.status == ProductStatus.PUBLISHED, Product.deleted_at.is_(None)
        )


class SqlBrandRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, brand_id: int) -> Brand | None:
        return self._session.scalar(
            select(Brand).where(Brand.id == brand_id, Brand.deleted_at.is_(None))
        )

    def authorization(self, authorization_id: int) -> BrandAuthorization | None:
        return self._session.get(BrandAuthorization, authorization_id)

    def all_active(self) -> list[Brand]:
        return list(
            self._session.scalars(
                select(Brand).where(Brand.deleted_at.is_(None)).order_by(Brand.name)
            )
        )


class SqlRateRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def latest(self, base: str, quote: str) -> Decimal | None:
        row = self.current(base, quote)
        return row.rate if row else None

    def current(self, base: str, quote: str) -> ExchangeRate | None:
        return self._session.scalar(
            select(ExchangeRate)
            .where(ExchangeRate.base_currency == base, ExchangeRate.quote_currency == quote)
            .order_by(ExchangeRate.effective_at.desc(), ExchangeRate.id.desc())
            .limit(1)
        )


class SqlCartRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def by_token(self, token: str) -> Cart | None:
        return self._session.scalar(select(Cart).where(Cart.session_token == token))

    def by_customer(self, customer_id: int) -> Cart | None:
        query = select(Cart).where(Cart.customer_id == customer_id).order_by(Cart.id.desc())
        return self._session.scalar(query.limit(1))


class SqlSellerRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def by_user(self, user_id: int) -> Seller | None:
        return self._session.scalar(select(Seller).where(Seller.user_id == user_id))

    def by_slug(self, slug: str) -> Seller | None:
        return self._session.scalar(select(Seller).where(Seller.slug == slug))

    def all(self) -> list[Seller]:
        return list(self._session.scalars(select(Seller).order_by(Seller.slug)))


class SqlStatsRepository:
    """Dashboard reads: the database filters and counts, so a large history stays fast."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._kept: list[object] = []

    def paid_orders(self, start: date, end: date, statuses: Collection[OrderStatus]) -> list[Order]:
        """Orders paid between start and end, both days included, with what their lines need."""

        first = datetime.combine(start, time.min)
        after = datetime.combine(end + timedelta(days=1), time.min)
        orders = list(
            self._session.scalars(
                select(Order)
                .where(Order.status.in_(statuses), Order.paid_at >= first, Order.paid_at < after)
                .options(selectinload(Order.items), selectinload(Order.bundle_plans))
            )
        )
        # Loaded once here, the variants and offers of every line are then read from the session.
        # The session only holds weak references: keeping them here keeps them in its identity map.
        lines = [item for order in orders for item in order.items]
        for ids in _chunks(sorted({item.variant_id for item in lines})):
            self._kept += self._session.scalars(
                select(ProductVariant)
                .where(ProductVariant.id.in_(ids))
                .options(
                    joinedload(ProductVariant.product).joinedload(Product.category),
                    joinedload(ProductVariant.product).joinedload(Product.brand),
                )
            ).all()
        offers: list[SupplierOffer] = []
        for ids in _chunks(sorted({item.offer_id for item in lines})):
            offers += self._session.scalars(
                select(SupplierOffer)
                .where(SupplierOffer.id.in_(ids))
                .options(joinedload(SupplierOffer.supplier_product))
            ).all()
        self._kept += offers
        for ids in _chunks(sorted({o.supplier_product.supplier_id for o in offers})):
            self._kept += self._session.scalars(select(Supplier).where(Supplier.id.in_(ids))).all()
        return orders

    def supplier_orders(self, order_ids: Collection[int]) -> list[SupplierOrder]:
        found: list[SupplierOrder] = []
        for ids in _chunks(sorted(order_ids)):
            query = select(SupplierOrder).where(SupplierOrder.order_id.in_(ids))
            found.extend(self._session.scalars(query.order_by(SupplierOrder.id)))
        return found

    def refunds(self, first: datetime, last: datetime) -> list[tuple[Decimal, str]]:
        rows = self._session.execute(
            select(Refund.amount, Payment.currency)
            .join(Payment, Payment.id == Refund.payment_id)
            .where(
                Refund.status == RefundStatus.SUCCEEDED,
                Refund.created_at >= first,
                Refund.created_at <= last,
            )
        )
        return [(amount, currency) for amount, currency in rows]

    def refunded(self, order_ids: Collection[int]) -> dict[int, Decimal]:
        """What was paid back on each of these orders, when anything was."""

        found: dict[int, Decimal] = {}
        for ids in _chunks(sorted(order_ids)):
            rows = self._session.execute(
                select(Payment.order_id, func.sum(Refund.amount))
                .join(Payment, Payment.id == Refund.payment_id)
                .where(Payment.order_id.in_(ids), Refund.status == RefundStatus.SUCCEEDED)
                .group_by(Payment.order_id)
            )
            found.update((order_id, amount) for order_id, amount in rows)
        return found

    def visits(self, start: date, end: date) -> dict[str, object]:
        """A visitor is counted once per day."""

        period = Visit.day.between(start, end)
        views, people = func.sum(Visit.views), func.count(func.distinct(Visit.visitor))

        def ranked(column: InstrumentedAttribute[str]) -> list[dict[str, object]]:
            rows = self._session.execute(
                select(column, views, people)
                .where(period, column != "")
                .group_by(column)
                .order_by(people.desc(), views.desc(), column)
                .limit(20)
            )
            return [{"label": label, "views": int(v), "visitors": n} for label, v, n in rows]

        total, visitors = self._session.execute(select(views, people).where(period)).one()
        return {
            "views": int(total or 0),
            "visitors": visitors,
            "pages": ranked(Visit.path),
            "referrers": ranked(Visit.referrer),
            "languages": ranked(Visit.language),
        }

    def new_customers(self, first: datetime, last: datetime) -> int:
        query = select(func.count(Customer.id)).where(
            Customer.created_at >= first, Customer.created_at <= last
        )
        return self._session.scalar(query) or 0

    def department_orders(
        self, types: Collection[ProductType], open_statuses: Collection[SupplierOrderStatus]
    ) -> tuple[dict[OrderStatus, int], int]:
        """Orders with at least one line of these types, by status; their open supplier orders."""

        orders = _lines_of(types).with_only_columns(OrderItem.order_id)
        statuses = {
            status: count
            for status, count in self._session.execute(
                select(Order.status, func.count(Order.id))
                .where(Order.id.in_(orders))
                .group_by(Order.status)
            )
        }
        open_parts = self._session.scalar(
            select(func.count(SupplierOrder.id)).where(
                SupplierOrder.order_id.in_(orders), SupplierOrder.status.in_(open_statuses)
            )
        )
        return statuses, open_parts or 0

    def department_stock(
        self, types: Collection[ProductType], limit: int
    ) -> tuple[dict[str, int], list[dict[str, object]]]:
        """Published items of these types; the sellable variants no supplier has in stock."""

        live = and_(
            Product.status == ProductStatus.PUBLISHED,
            Product.deleted_at.is_(None),
            Product.product_type.in_(types),
        )
        offers = (
            select(
                SupplierOffer.variant_id,
                func.count(SupplierOffer.id).label("offers"),
                func.max(SupplierOffer.stock_quantity).label("stock"),
            )
            .join(SupplierProduct, SupplierOffer.supplier_product_id == SupplierProduct.id)
            .join(Supplier, SupplierProduct.supplier_id == Supplier.id)
            .where(SupplierOffer.is_active, Supplier.is_active, Supplier.deleted_at.is_(None))
            .group_by(SupplierOffer.variant_id)
            .subquery()
        )
        stock = func.coalesce(offers.c.stock, 0)
        sellable = (
            select(Product.id)
            .join(ProductVariant, ProductVariant.product_id == Product.id)
            .outerjoin(offers, offers.c.variant_id == ProductVariant.id)
            .where(live, ProductVariant.is_active, ProductVariant.deleted_at.is_(None))
        )
        count = func.count
        products = self._session.scalar(select(count(Product.id)).where(live)) or 0
        in_stock = sellable.where(stock > 0).subquery()
        stocked = self._session.scalar(select(count(func.distinct(in_stock.c.id))))
        missing = sellable.where(stock <= 0)
        unavailable = self._session.scalar(select(count()).select_from(missing.subquery())) or 0
        suppliers = self._session.scalar(
            select(count(func.distinct(SupplierProduct.supplier_id)))
            .select_from(SupplierOffer)
            .join(SupplierProduct, SupplierOffer.supplier_product_id == SupplierProduct.id)
            .join(Supplier, SupplierProduct.supplier_id == Supplier.id)
            .join(ProductVariant, ProductVariant.id == SupplierOffer.variant_id)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(
                live,
                ProductVariant.is_active,
                ProductVariant.deleted_at.is_(None),
                SupplierOffer.is_active,
                Supplier.is_active,
                Supplier.deleted_at.is_(None),
            )
        )
        rows = self._session.execute(
            missing.with_only_columns(
                Product.id,
                Product.title,
                ProductVariant.sku,
                ProductVariant.name,
                ProductVariant.attributes,
                ProductVariant.color,
                func.coalesce(offers.c.offers, 0),
            )
            .order_by(Product.title, ProductVariant.id)
            .limit(limit)
        )
        counts = {
            "active_products": products,
            "out_of_stock": products - (stocked or 0),
            "unavailable_variants": unavailable,
            "active_suppliers": suppliers or 0,
        }
        return counts, [
            {
                "product_id": product_id,
                "product": title,
                "sku": sku,
                "variant": name,
                "size": (attributes or {}).get("size"),
                "color": color,
                "offers": offers_count,
            }
            for product_id, title, sku, name, attributes, color, offers_count in rows
        ]

    def department_returns(
        self, types: Collection[ProductType], start: date, end: date
    ) -> tuple[int, list[dict[str, object]]]:
        """Requests still to decide, whatever their date; requests of the period by reason."""

        lines = _lines_of(types).with_only_columns(OrderItem.id)
        waiting = self._session.scalar(
            select(func.count(ReturnRequest.id)).where(
                ReturnRequest.order_item_id.in_(lines),
                ReturnRequest.status == ReturnStatus.REQUESTED,
            )
        )
        first = datetime.combine(start, time.min)
        after = datetime.combine(end + timedelta(days=1), time.min)
        reasons = self._session.execute(
            select(ReturnRequest.reason, func.count(ReturnRequest.id))
            .where(
                ReturnRequest.order_item_id.in_(lines),
                ReturnRequest.created_at >= first,
                ReturnRequest.created_at < after,
            )
            .group_by(ReturnRequest.reason)
        )
        ranked = sorted(((reason.value, n) for reason, n in reasons), key=lambda r: (-r[1], r[0]))
        return waiting or 0, [{"reason": reason, "requests": n} for reason, n in ranked]


def _lines_of(types: Collection[ProductType]) -> Select[tuple[OrderItem]]:
    """Order lines whose article is of one of these types."""

    return (
        select(OrderItem)
        .join(ProductVariant, ProductVariant.id == OrderItem.variant_id)
        .join(Product, Product.id == ProductVariant.product_id)
        .where(Product.product_type.in_(types))
    )


def _chunks(ids: list[int], size: int = 500) -> Generator[list[int]]:
    """IN lists kept short: databases cap the number of bound parameters."""

    for start in range(0, len(ids), size):
        yield ids[start : start + size]


class SqlUnitOfWork:
    def __init__(self, session: Session) -> None:
        self._session = session
        self.users: UserRepository = SqlUserRepository(session)
        self.catalog: CatalogRepository = SqlCatalogRepository(session)
        self.brands: BrandRepository = SqlBrandRepository(session)
        self.rates: RateRepository = SqlRateRepository(session)
        self.carts: CartRepository = SqlCartRepository(session)
        self.sellers: SellerRepository = SqlSellerRepository(session)
        self.stats: StatsRepository = SqlStatsRepository(session)

    def add(self, entity: object) -> None:
        self._session.add(entity)

    def delete(self, entity: object) -> None:
        self._session.delete(entity)

    def flush(self) -> None:
        self._session.flush()

    def get[EntityT](self, entity_type: type[EntityT], identifier: int) -> EntityT | None:
        return self._session.get(entity_type, identifier)

    def list_all[EntityT](self, entity_type: type[EntityT]) -> list[EntityT]:
        return list(self._session.scalars(select(entity_type)))

    def find[EntityT](self, entity_type: type[EntityT], **equals: object) -> list[EntityT]:
        order = entity_type.id  # type: ignore[attr-defined]
        return list(self._session.scalars(select(entity_type).filter_by(**equals).order_by(order)))

    def lock[EntityT](self, entity_type: type[EntityT], identifier: int) -> EntityT | None:
        """SELECT ... FOR UPDATE, so two workers cannot claim the same row."""

        return self._session.get(entity_type, identifier, with_for_update=True)


def unit_of_work_factory(
    database: Database,
) -> Callable[[], AbstractContextManager[UnitOfWork]]:
    @contextmanager
    def factory() -> Generator[UnitOfWork, None, None]:
        with database.session() as session:
            yield SqlUnitOfWork(session)

    return factory
