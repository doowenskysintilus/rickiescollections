"""Closed sets of business states, independent of persistence and transport."""

from enum import StrEnum


class BrandType(StrEnum):
    OWN_BRAND = "OWN_BRAND"
    THIRD_PARTY_BRAND = "THIRD_PARTY_BRAND"


class AuthorizationStatus(StrEnum):
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class ShippingStatus(StrEnum):
    """The team's transport decision for one supplier item, from what the supplier wrote."""

    REVIEW_REQUIRED = "SHIPPING_REVIEW_REQUIRED"
    APPROVED = "SHIPPING_APPROVED"
    RESTRICTED = "SHIPPING_RESTRICTED"  # sold, with the restrictions recorded
    DESTINATION_NOT_SUPPORTED = "DESTINATION_NOT_SUPPORTED"


class SupplierStatus(StrEnum):
    """The team's decision about a supplier; separate from what its API has proven."""

    NOT_VERIFIED = "NOT_VERIFIED"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    API_AVAILABLE = "API_AVAILABLE"  # verified, with official API documentation
    MANUAL_INTEGRATION = "MANUAL_INTEGRATION"  # verified, orders placed by hand
    INACTIVE = "INACTIVE"
    REJECTED = "REJECTED"


APPROVED_SUPPLIERS = frozenset(
    {SupplierStatus.VERIFIED, SupplierStatus.API_AVAILABLE, SupplierStatus.MANUAL_INTEGRATION}
)
BLOCKED_SUPPLIERS = frozenset({SupplierStatus.INACTIVE, SupplierStatus.REJECTED})


class ProductType(StrEnum):
    HUMAN_HAIR = "HUMAN_HAIR"
    SYNTHETIC_HAIR = "SYNTHETIC_HAIR"
    HAIRCARE = "HAIRCARE"
    ACCESSORY = "ACCESSORY"
    STYLING_TOOL = "STYLING_TOOL"
    JEWELRY = "JEWELRY"
    MAKEUP = "MAKEUP"
    FRAGRANCE = "FRAGRANCE"
    APPAREL = "APPAREL"
    FOOTWEAR = "FOOTWEAR"
    BAG = "BAG"
    FASHION_ACCESSORY = "FASHION_ACCESSORY"


# Sold only with a cosmetic compliance record; opened items are never restocked.
COSMETIC_TYPES = frozenset({ProductType.MAKEUP, ProductType.FRAGRANCE})
# The fashion department: clothes, shoes, bags and leather goods, fashion accessories.
FASHION_TYPES = frozenset(
    {ProductType.APPAREL, ProductType.FOOTWEAR, ProductType.BAG, ProductType.FASHION_ACCESSORY}
)


class FashionAudience(StrEnum):
    WOMEN = "WOMEN"
    MEN = "MEN"
    UNISEX = "UNISEX"
    GIRLS = "GIRLS"
    BOYS = "BOYS"
    BABY = "BABY"


class FashionMaterial(StrEnum):
    """Only materials a supplier or the brand names; never inferred from a photo."""

    COTTON = "COTTON"
    ORGANIC_COTTON = "ORGANIC_COTTON"
    POLYESTER = "POLYESTER"
    RECYCLED_POLYESTER = "RECYCLED_POLYESTER"
    LINEN = "LINEN"
    WOOL = "WOOL"
    CASHMERE = "CASHMERE"
    SILK = "SILK"
    VISCOSE = "VISCOSE"
    ELASTANE = "ELASTANE"
    NYLON = "NYLON"
    ACRYLIC = "ACRYLIC"
    DENIM = "DENIM"
    GENUINE_LEATHER = "GENUINE_LEATHER"
    SUEDE = "SUEDE"
    NUBUCK = "NUBUCK"
    SYNTHETIC_LEATHER = "SYNTHETIC_LEATHER"  # also called faux leather or PU leather
    TEXTILE = "TEXTILE"
    MESH = "MESH"
    CANVAS = "CANVAS"
    RUBBER = "RUBBER"
    SYNTHETIC = "SYNTHETIC"
    RECYCLED = "RECYCLED"
    METAL = "METAL"
    OTHER = "OTHER"


# Animal leathers: a claim that must name where it is stated.
LEATHERS = frozenset(
    {FashionMaterial.GENUINE_LEATHER, FashionMaterial.SUEDE, FashionMaterial.NUBUCK}
)


class FragranceAudience(StrEnum):
    WOMEN = "WOMEN"
    MEN = "MEN"
    UNISEX = "UNISEX"


class FragranceConcentration(StrEnum):
    EXTRAIT = "EXTRAIT"
    EAU_DE_PARFUM = "EAU_DE_PARFUM"
    EAU_DE_TOILETTE = "EAU_DE_TOILETTE"
    EAU_DE_COLOGNE = "EAU_DE_COLOGNE"
    BODY_MIST = "BODY_MIST"
    HAIR_MIST = "HAIR_MIST"
    SCENTED_SPRAY = "SCENTED_SPRAY"
    SCENTED_DEODORANT = "SCENTED_DEODORANT"


class FragranceFamily(StrEnum):
    FLORAL = "FLORAL"
    FRUITY = "FRUITY"
    WOODY = "WOODY"
    FRESH = "FRESH"
    SPICY = "SPICY"
    ORIENTAL = "ORIENTAL"
    GOURMAND = "GOURMAND"


class FragranceIntensity(StrEnum):
    LIGHT = "LIGHT"
    MODERATE = "MODERATE"
    STRONG = "STRONG"


class ProductStatus(StrEnum):
    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class OrderStatus(StrEnum):
    PENDING_PAYMENT = "PENDING_PAYMENT"
    PAID = "PAID"
    PROCESSING = "PROCESSING"
    PARTIALLY_SHIPPED = "PARTIALLY_SHIPPED"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"
    REQUIRES_ATTENTION = "REQUIRES_ATTENTION"


class SupplierOrderStatus(StrEnum):
    PENDING = "PENDING"
    SUBMITTING = "SUBMITTING"
    SUBMITTED = "SUBMITTED"
    CONFIRMED = "CONFIRMED"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"  # outcome ambiguous (timeout): reconcile, never resubmit blindly
    CANCELLED = "CANCELLED"


class PaymentStatus(StrEnum):
    PENDING = "PENDING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"
    REFUNDED = "REFUNDED"


class RefundStatus(StrEnum):
    PENDING = "PENDING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class ShipmentStatus(StrEnum):
    LABEL_CREATED = "LABEL_CREATED"
    IN_TRANSIT = "IN_TRANSIT"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    EXCEPTION = "EXCEPTION"


class WebhookStatus(StrEnum):
    RECEIVED = "RECEIVED"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"
    IGNORED = "IGNORED"


class QualityStatus(StrEnum):
    """Evidence review of a jewelry item. Only a person may move it to VERIFIED."""

    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    DOCUMENTATION_RECEIVED = "DOCUMENTATION_RECEIVED"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class QualityDocumentKind(StrEnum):
    MATERIAL_DECLARATION = "MATERIAL_DECLARATION"
    SILVER_925_CERTIFICATE = "SILVER_925_CERTIFICATE"
    LAB_REPORT = "LAB_REPORT"
    NICKEL_RELEASE = "NICKEL_RELEASE"
    LEAD_CADMIUM = "LEAD_CADMIUM"
    SUPPLIER_DOCUMENT = "SUPPLIER_DOCUMENT"


class ReturnReason(StrEnum):
    DEFECT = "DEFECT"
    WRONG_ITEM = "WRONG_ITEM"
    DAMAGED = "DAMAGED"
    LOST = "LOST"
    CHANGE_OF_MIND = "CHANGE_OF_MIND"
    # Cosmetics
    WRONG_SHADE = "WRONG_SHADE"
    ADVERSE_REACTION = "ADVERSE_REACTION"
    EXPIRED = "EXPIRED"
    DEFECTIVE_PACKAGING = "DEFECTIVE_PACKAGING"
    # Fashion: the size or colour chosen does not suit (the right item was sent).
    WRONG_SIZE = "WRONG_SIZE"
    WRONG_COLOR = "WRONG_COLOR"
    NOT_AS_DESCRIBED = "NOT_AS_DESCRIBED"


class PackageState(StrEnum):
    """Condition of a returned cosmetic, as the customer declares it."""

    UNOPENED = "UNOPENED"
    OPENED = "OPENED"
    SEAL_BROKEN = "SEAL_BROKEN"


class Market(StrEnum):
    US = "US"
    CA = "CA"
    EU = "EU"


class MarketReviewStatus(StrEnum):
    """A person's decision for one market, made on recorded evidence only."""

    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class CosmeticDocumentKind(StrEnum):
    SAFETY_ASSESSMENT = "SAFETY_ASSESSMENT"  # safety substantiation / EU CPSR
    PRODUCT_INFORMATION_FILE = "PRODUCT_INFORMATION_FILE"  # EU PIF
    CPNP_NOTIFICATION = "CPNP_NOTIFICATION"  # EU portal notification
    HEALTH_CANADA_NOTIFICATION = "HEALTH_CANADA_NOTIFICATION"  # Cosmetic Notification Form
    FDA_PRODUCT_LISTING = "FDA_PRODUCT_LISTING"  # MoCRA product listing
    LABEL_ARTWORK = "LABEL_ARTWORK"
    CERTIFICATE_OF_ANALYSIS = "CERTIFICATE_OF_ANALYSIS"
    SUPPLIER_DECLARATION = "SUPPLIER_DECLARATION"  # recorded, never sufficient alone


class IntegrationState(StrEnum):
    WAITING_FOR_ACCESS = "WAITING_FOR_ACCESS"
    WAITING_FOR_DOCUMENTATION = "WAITING_FOR_DOCUMENTATION"
    CONFIGURED = "CONFIGURED"
    CONNECTED = "CONNECTED"
    TESTED = "TESTED"
    ACTIVE = "ACTIVE"
    MANUAL_MODE = "MANUAL_MODE"
    DISABLED = "DISABLED"


class ReturnStatus(StrEnum):
    REQUESTED = "REQUESTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ReturnResolution(StrEnum):
    REFUND = "REFUND"
    REPLACEMENT = "REPLACEMENT"
    EXCHANGE = "EXCHANGE"  # another size or colour of the same product, ordered by hand


class CollectionKind(StrEnum):
    COLLECTION = "COLLECTION"  # a theme or a season: Casual, Été...
    LOOK = "LOOK"  # pieces worn together, each bought on its own


class BundleType(StrEnum):
    SINGLE_SUPPLIER_PHYSICAL_BUNDLE = "SINGLE_SUPPLIER_PHYSICAL_BUNDLE"
    MULTI_SUPPLIER_VIRTUAL_BUNDLE = "MULTI_SUPPLIER_VIRTUAL_BUNDLE"
    CUSTOMIZABLE_BUNDLE = "CUSTOMIZABLE_BUNDLE"
    GIFT_SET = "GIFT_SET"
    SUBSCRIPTION_BOX = "SUBSCRIPTION_BOX"  # never activated until fulfillment is validated


class BundleStatus(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    DISABLED = "DISABLED"


class BundlePricing(StrEnum):
    FIXED = "FIXED"
    PERCENT_OFF = "PERCENT_OFF"


class PackagingCapability(StrEnum):
    CUSTOM_LOGO_PACKAGING = "CUSTOM_LOGO_PACKAGING"
    BRANDED_GIFT_BOX = "BRANDED_GIFT_BOX"
    CUSTOM_INSERTS = "CUSTOM_INSERTS"
    THANK_YOU_CARDS = "THANK_YOU_CARDS"
    CUSTOM_POUCHES = "CUSTOM_POUCHES"
    PRODUCT_ENGRAVING = "PRODUCT_ENGRAVING"
    KIT_ASSEMBLY = "KIT_ASSEMBLY"
    MULTI_PRODUCT_KITTING = "MULTI_PRODUCT_KITTING"
    BLIND_DROPSHIPPING = "BLIND_DROPSHIPPING"
    CUSTOM_OUTER_PACKAGING = "CUSTOM_OUTER_PACKAGING"
    # Private label
    CUSTOM_BOTTLE = "CUSTOM_BOTTLE"
    CUSTOM_CAP = "CUSTOM_CAP"
    CUSTOM_LABEL = "CUSTOM_LABEL"
    PACKAGING_STORAGE = "PACKAGING_STORAGE"  # keeps our packaging in its warehouse


class PackagingStatus(StrEnum):
    """Only CONFIRMED (the supplier said so to us, in writing) may be sold."""

    ADVERTISED = "ADVERTISED"  # read on the supplier's site
    CONFIRMED = "CONFIRMED"
    NOT_OFFERED = "NOT_OFFERED"
