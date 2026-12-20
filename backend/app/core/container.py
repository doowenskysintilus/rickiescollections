"""Composition root for dependency injection."""

from dataclasses import dataclass
from pathlib import Path

from redis import Redis

from app.application.interfaces.health import ReadinessProbe
from app.application.services.account_service import AccountService
from app.application.services.auth_service import AuthService
from app.application.services.brand_service import BrandService
from app.application.services.bundle_service import BundleService
from app.application.services.cart_service import CartService
from app.application.services.catalog_service import CatalogService
from app.application.services.checkout_service import CheckoutService
from app.application.services.class_service import ClassService
from app.application.services.collection_service import CollectionService
from app.application.services.cosmetic_service import CosmeticService
from app.application.services.fulfillment_service import FulfillmentService
from app.application.services.health_service import HealthService
from app.application.services.link_import_service import LinkImportService
from app.application.services.media_service import MediaService
from app.application.services.notification_service import NotificationService
from app.application.services.order_service import OrderService
from app.application.services.payout_service import PayoutService
from app.application.services.photo_search_service import PhotoSearchService
from app.application.services.pricing_service import FeeSchedule, PricingService
from app.application.services.quality_service import QualityService
from app.application.services.rate_service import RateService
from app.application.services.review_service import FavoriteService, ReviewService
from app.application.services.reward_service import RewardService
from app.application.services.sale_service import SaleService
from app.application.services.seller_service import SellerService
from app.application.services.shipping_review_service import ShippingReviewService
from app.application.services.stats_service import StatsService
from app.application.services.store_settings_service import (
    LiveShipping,
    StoreSettingsService,
    StoreValues,
)
from app.application.services.supplier_access import SupplierAccess
from app.application.services.supplier_profile_service import SupplierProfileService
from app.application.services.supplier_service import SupplierService
from app.application.services.supplier_sync_service import SupplierSyncService
from app.application.services.syncee_webhook_service import SynceeWebhookService
from app.application.services.todo_service import TodoService
from app.application.services.user_admin_service import UserAdminService
from app.application.services.visit_service import VisitService
from app.core.config.settings import Settings
from app.core.database.database import Database
from app.domain.value_objects.statuses import QualityDocumentKind
from app.infrastructure.health.probes import DatabaseReadinessProbe, RedisReadinessProbe
from app.infrastructure.mail.smtp import smtp_sender
from app.infrastructure.payments.stripe_gateway import StripeGateway
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.rates.bank_of_canada import read_rates
from app.infrastructure.repositories.sqlalchemy_repositories import unit_of_work_factory
from app.infrastructure.security.credential_cipher import CredentialCipher
from app.infrastructure.storage.backup import R2Backups, dump
from app.infrastructure.storage.media_store import (
    LocalMediaStore,
    MediaStore,
    R2MediaStore,
    r2_client,
)
from app.infrastructure.suppliers.registry import AdapterRegistry
from app.infrastructure.vision.encoder import ImageEncoder
from app.infrastructure.web.product_page import read_product_page


@dataclass(slots=True)
class Container:
    database: Database
    health_service: HealthService
    auth_service: AuthService
    visit_service: VisitService
    catalog_service: CatalogService
    brand_service: BrandService
    supplier_service: SupplierService
    supplier_profile_service: SupplierProfileService
    pricing_service: PricingService
    user_admin_service: UserAdminService
    sale_service: SaleService
    cart_service: CartService
    bundle_service: BundleService
    collection_service: CollectionService
    account_service: AccountService
    seller_service: SellerService
    class_service: ClassService
    reward_service: RewardService
    payout_service: PayoutService
    todo_service: TodoService
    supplier_sync_service: SupplierSyncService
    syncee_webhook_service: SynceeWebhookService
    quality_service: QualityService
    cosmetic_service: CosmeticService
    fulfillment_service: FulfillmentService
    order_service: OrderService
    adapters: AdapterRegistry
    media_service: MediaService
    photo_search_service: PhotoSearchService
    link_import_service: LinkImportService
    checkout_service: CheckoutService
    stats_service: StatsService
    shipping_review_service: ShippingReviewService
    favorite_service: FavoriteService
    review_service: ReviewService
    rate_service: RateService
    notification_service: NotificationService
    store_settings_service: StoreSettingsService
    cipher: CredentialCipher
    backups: R2Backups | None

    def back_up(self) -> int:
        """Returns the size of today's copy, 0 when no private bucket is configured."""

        if self.backups is None:
            return 0
        content = dump(self.database.engine, self.cipher)
        self.backups.keep(content, utcnow().date())
        return len(content)


def build_media_store(settings: Settings) -> MediaStore:
    if settings.media_storage == "r2":
        return R2MediaStore.connect(
            settings.r2_account_id,
            settings.r2_bucket,
            settings.r2_access_key_id,
            settings.r2_secret_access_key.get_secret_value(),
            settings.r2_public_url,
        )
    return LocalMediaStore(Path(settings.media_root))


def build_container(settings: Settings, database: Database | None = None) -> Container:
    database = database or Database(settings)
    # "memory://" means no Redis (free hosting): limits are counted in the process.
    redis_url = settings.redis_url.get_secret_value()
    probes: tuple[ReadinessProbe, ...] = (DatabaseReadinessProbe(database),)
    if not redis_url.startswith("memory://"):
        redis_client = Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            health_check_interval=30,
        )
        probes += (RedisReadinessProbe(redis_client),)
    uow = unit_of_work_factory(database)
    media_store, encoder = build_media_store(settings), ImageEncoder()
    adapters = AdapterRegistry(settings)
    cipher = CredentialCipher(settings)
    access = SupplierAccess(cipher, adapters)
    cart_service = CartService(uow)
    # The environment gives the first values; the dashboard can change them afterwards.
    store = StoreSettingsService(
        uow,
        StoreValues(
            payment_fee_rate=settings.payment_fee_rate,
            payment_fee_fixed=settings.payment_fee_fixed,
            min_margin_rate=settings.min_margin_rate,
            shipping_flat_cad=settings.shipping_flat_cad,
            shipping_flat_usd=settings.shipping_flat_usd,
            automatic_tax=settings.stripe_automatic_tax,
            exchange_rate_source=settings.exchange_rate_source,
        ),
    )
    fees = FeeSchedule.live(
        lambda: (
            (now := store.current()).payment_fee_rate,
            now.payment_fee_fixed,
            now.min_margin_rate,
        )
    )
    checkout_service = CheckoutService(
        uow,
        cart_service,
        StripeGateway(
            settings.stripe_secret_key.get_secret_value(),
            settings.stripe_webhook_secret.get_secret_value(),
            settings.stripe_api_base,
            automatic_tax=lambda: store.current().automatic_tax,
            payment_methods=lambda: store.current().payment_methods,
        ),
        settings.site_url,
        LiveShipping(store),
        fees,
    )
    sync_service = SupplierSyncService(uow, access, fees)
    fulfillment_service = FulfillmentService(uow, access)
    notifications = NotificationService(uow, smtp_sender(settings), settings.site_url)
    order_service = OrderService(uow, checkout_service.gateway)
    class_service, reward_service = ClassService(uow, fees), RewardService(uow)
    backups = None
    if settings.r2_backup_bucket:
        secret = settings.r2_secret_access_key.get_secret_value()
        backups = R2Backups(
            r2_client(settings.r2_account_id, settings.r2_access_key_id, secret),
            settings.r2_backup_bucket,
        )
    return Container(
        database=database,
        health_service=HealthService(probes=probes),
        auth_service=AuthService(uow, cipher, notifications, settings.mfa_enforced),
        visit_service=VisitService(uow, settings.secret_key.get_secret_value()),
        user_admin_service=UserAdminService(uow),
        sale_service=SaleService(uow, fees),
        cart_service=cart_service,
        checkout_service=checkout_service,
        account_service=AccountService(uow),
        seller_service=SellerService(uow),
        class_service=class_service,
        reward_service=reward_service,
        payout_service=PayoutService(uow),
        todo_service=TodoService(uow, order_service, class_service, reward_service),
        catalog_service=CatalogService(uow),
        brand_service=BrandService(uow),
        supplier_service=SupplierService(uow, access),
        supplier_profile_service=SupplierProfileService(uow),
        supplier_sync_service=sync_service,
        syncee_webhook_service=SynceeWebhookService(
            uow, settings.syncee_hmac_key.get_secret_value(), sync_service, fulfillment_service
        ),
        quality_service=QualityService(
            uow,
            [
                QualityDocumentKind(kind)
                for kind in settings.parse_csv(settings.jewelry_required_documents)
            ],
        ),
        cosmetic_service=CosmeticService(uow),
        fulfillment_service=fulfillment_service,
        order_service=order_service,
        adapters=adapters,
        media_service=MediaService(uow, media_store, encoder),
        photo_search_service=PhotoSearchService(uow, media_store, encoder),
        link_import_service=LinkImportService(uow, read_product_page),
        pricing_service=PricingService(uow, fees),
        bundle_service=BundleService(uow, fees),
        collection_service=CollectionService(uow),
        stats_service=StatsService(uow, fees),
        shipping_review_service=ShippingReviewService(uow),
        favorite_service=FavoriteService(uow),
        review_service=ReviewService(uow),
        rate_service=RateService(
            uow,
            read_rates,
            lambda: store.current().exchange_rate_source == "bank_of_canada",
        ),
        store_settings_service=store,
        notification_service=notifications,
        cipher=cipher,
        backups=backups,
    )
