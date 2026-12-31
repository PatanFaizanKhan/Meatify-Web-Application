import hashlib
import logging
import os
import re
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Category, Inventory, Product, ProductImage, ServiceablePincode, Subcategory, User
from app.security import hash_password

CATEGORIES = [
    ("Chicken", "chicken", "Fresh cuts and everyday favourites.", 1),
    ("Mutton", "mutton", "Tender cuts for a hearty meal.", 2),
    ("Fish & Seafood", "seafood", "Carefully selected catch and seafood.", 3),
    ("Eggs", "eggs", "Farm-fresh eggs for every day.", 4),
]
CATEGORY_PLACEHOLDERS = {
    "chicken": "/placeholders/chicken.svg",
    "mutton": "/placeholders/mutton.svg",
    "seafood": "/placeholders/seafood.svg",
    "eggs": "/placeholders/eggs.svg",
}
CATEGORY_IMAGE_DEFAULTS = {
    "chicken": ("/product-images/chicken-category.jpg", "Fresh whole chicken with drumsticks"),
    "mutton": (
        "/product-images/mutton-category.jpg",
        "Fresh raw mutton cuts",
    ),
    "seafood": ("/product-images/fish-category.jpg", "Fresh whole fish on ice with lemon and herbs"),
    "eggs": ("/product-images/eggs-category.jpg", "Fresh white eggs in a woven basket"),
}
SUBCATEGORY_IMAGE_DEFAULTS = {
    ("chicken", "Chicken Breast Boneless"): (
        "/product-images/chicken-breast.jpg",
        "Fresh raw boneless chicken breast",
    ),
    ("chicken", "Boneless Chicken"): (
        "/product-images/chicken-boneless-cubes.jpg",
        "Fresh boneless chicken cubes with parsley garnish",
    ),
    ("chicken", "Curry Cuts"): (
        "/product-images/chicken-curry-cut-platter.jpg",
        "Fresh bone-in chicken curry cuts on a platter",
    ),
    ("chicken", "Special Chicken Cuts"): (
        "/product-images/chicken-drumsticks.jpg",
        "Fresh raw chicken drumsticks",
    ),
    ("chicken", "Chicken Drumstick"): (
        "/product-images/chicken-drumsticks.jpg",
        "Fresh raw chicken drumsticks",
    ),
    ("chicken", "Chicken Lollipop"): (
        "/product-images/chicken-lollipop.jpg",
        "Fresh raw chicken lollipop cuts arranged on a plate",
    ),
    ("chicken", "Liver"): (
        "/product-images/chicken-livers.jpg",
        "Fresh raw chicken livers, cleaned and ready to cook",
    ),
    ("mutton", "Boneless Mutton"): (
        "/product-images/mutton-boneless.jpg",
        "Fresh raw boneless mutton cubes",
    ),
    ("mutton", "Mutton Curry Cuts"): (
        "/product-images/mutton-curry-cut.jpg",
        "Fresh raw mutton curry cuts",
    ),
    ("mutton", "Mutton Kheema"): (
        "/product-images/mutton-keema-fresh.jpg",
        "Fresh minced mutton",
    ),
    ("mutton", "Special Mutton Cuts"): (
        "/product-images/mutton-special-cuts.jpg",
        "Fresh raw lamb ribs",
    ),
    ("seafood", "Fish"): (
        "/product-images/pomfret.png",
        "Fresh pomfret fish",
    ),
    ("seafood", "Prawns"): (
        "/product-images/prawns.jpg",
        "Fresh raw prawns",
    ),
    ("seafood", "Other Seafood"): (
        "/product-images/crab.jpg",
        "Fresh crabs",
    ),
    ("eggs", "Brown Eggs"): (
        "/product-images/brown-eggs.jpg",
        "Brown eggs in a carton",
    ),
    ("eggs", "Country Eggs"): (
        "/product-images/country-eggs-nest.jpg",
        "Farm eggs in a straw nest; representative country-egg photo",
    ),
    ("eggs", "Farm Fresh Classic Eggs"): (
        "/product-images/classic-eggs-bowl.jpg",
        "Fresh white eggs in a ceramic bowl",
    ),
}
LEGACY_CATEGORY_IMAGE_URLS = {
    ("chicken", "/product-images/chicken-breast.jpg"),
    ("mutton", "/product-images/mutton-curry-cuts.jpg"),
    ("seafood", "/product-images/pomfret.png"),
    ("eggs", "/product-images/classic-eggs.jpg"),
    ("mutton", "/product-images/goat-curry.jpg"),
    ("mutton", "/product-images/mutton-lamb-chops.jpg"),
    ("eggs", "/product-images/white-eggs.jpg"),
}
LEGACY_SUBCATEGORY_IMAGE_URLS = {
    ("mutton", "Mutton Curry Cuts", "/product-images/mutton-curry-cuts.jpg"),
    ("eggs", "Farm Fresh Classic Eggs", "/product-images/classic-eggs.jpg"),
    ("mutton", "Boneless Mutton", "/product-images/goat-curry.jpg"),
    ("mutton", "Mutton Curry Cuts", "/product-images/goat-curry.jpg"),
    ("mutton", "Special Mutton Cuts", "/product-images/goat-curry.jpg"),
    ("mutton", "Boneless Mutton", "/product-images/mutton-lamb-chops.jpg"),
    ("mutton", "Mutton Curry Cuts", "/product-images/mutton-lamb-chops.jpg"),
    ("mutton", "Special Mutton Cuts", "/product-images/mutton-lamb-chops.jpg"),
    ("eggs", "Farm Fresh Classic Eggs", "/product-images/white-eggs.jpg"),
}
LEGACY_MUTTON_PRODUCT_IMAGE_URLS = {
    "/product-images/goat-curry.jpg",
    "/product-images/mutton-lamb-chops.jpg",
    "/product-images/mutton-curry-cuts.jpg",
    "/product-images/mutton-mince.jpg",
    "/product-images/mutton-liver.jpg",
}
LEGACY_EGG_PRODUCT_IMAGE_URLS = {
    "/product-images/classic-eggs.jpg",
}
LEGACY_CHICKEN_PRODUCT_IMAGE_URLS = {
    "/product-images/chicken-pieces.jpg",
    "/product-images/chicken-mince.jpg",
}
PRODUCT_IMAGE_DEFAULTS = {
    "chicken-curry-cut": "/product-images/chicken-curry-cut-platter.jpg",
    "boneless-chicken-breast": "/product-images/chicken-breast.jpg",
    "chicken-drumsticks": "/product-images/chicken-drumsticks.jpg",
    "chicken-lollipop": "/product-images/chicken-lollipop.jpg",
    "chicken-keema": "/product-images/chicken-keema.jpg",
    "chicken-liver": "/product-images/chicken-livers.jpg",
    "chicken-boneless-cubes": "/product-images/chicken-boneless-cubes.jpg",
    "premium-mutton-curry-cut": "/product-images/mutton-curry-cut.jpg",
    "boneless-mutton-cubes": "/product-images/mutton-boneless.jpg",
    "mutton-keema": "/product-images/mutton-keema-fresh.jpg",
    "mutton-chops": "/product-images/mutton-chops.jpg",
    "mutton-ribs": "/product-images/mutton-special-cuts.jpg",
    "mutton-liver": "/product-images/mutton-liver-fresh.jpg",
    "fresh-rohu-steak": "/product-images/rohu-steaks.jpg",
    "whole-cleaned-prawns": "/product-images/peeled-prawns.jpg",
    "seer-fish-steaks": "/product-images/seer-fish-steaks.jpg",
    "white-pomfret-curry-cut": "/product-images/pomfret-curry-cut.jpg",
    "farm-fresh-white-eggs": "/product-images/classic-eggs-bowl.jpg",
    "country-eggs": "/product-images/country-eggs-nest.jpg",
    "free-range-brown-eggs": "/product-images/brown-eggs.jpg",
}
PRODUCT_IMAGE_GROUP_DEFAULTS = {
    "chicken-curry-medium-pieces": "/product-images/chicken-curry-cut-platter.jpg",
    "chicken-boneless-cubes": "/product-images/chicken-boneless-cubes.jpg",
    "boneless-chicken-breast": "/product-images/chicken-breast.jpg",
    "chicken-drumsticks": "/product-images/chicken-drumsticks.jpg",
    "chicken-lollipop": "/product-images/chicken-lollipop.jpg",
    "chicken-keema": "/product-images/chicken-keema.jpg",
    "chicken-liver": "/product-images/chicken-livers.jpg",
    "mutton-curry-with-bone": "/product-images/mutton-curry-cut.jpg",
    "mutton-curry-small-pieces": "/product-images/mutton-curry-cut.jpg",
    "mutton-curry-medium-pieces": "/product-images/mutton-biryani-cuts.jpg",
    "mutton-curry-large-pieces": "/product-images/mutton-curry-cut.jpg",
    "mutton-boneless-curry-cut": "/product-images/mutton-boneless.jpg",
    "mutton-boneless": "/product-images/mutton-boneless.jpg",
    "mutton-boneless-cubes": "/product-images/mutton-boneless.jpg",
    "mutton-boneless-strips": "/product-images/mutton-boneless.jpg",
    "mutton-boneless-mini-bites": "/product-images/mutton-boneless.jpg",
    "mutton-keema": "/product-images/mutton-keema-fresh.jpg",
    "mutton-chops": "/product-images/mutton-chops.jpg",
    "mutton-ribs": "/product-images/mutton-special-cuts.jpg",
    "mutton-liver": "/product-images/mutton-liver-fresh.jpg",
    "rohu-steaks": "/product-images/rohu-steaks.jpg",
    "peeled-deveined-prawns": "/product-images/peeled-prawns.jpg",
    "seer-fish-steaks": "/product-images/seer-fish-steaks.jpg",
    "pomfret-curry-cut": "/product-images/pomfret-curry-cut.jpg",
    "farm-fresh-classic-eggs": "/product-images/classic-eggs-bowl.jpg",
    "country-eggs-pack": "/product-images/country-eggs-nest.jpg",
    "brown-eggs": "/product-images/brown-eggs.jpg",
}

PRODUCTS = [
    ("Chicken Curry Cut", "chicken-curry-cut", "Skinless, bone-in medium pieces. Ideal for homestyle curries.", "https://images.unsplash.com/photo-1604503468506-a8da13d82791?auto=format&fit=crop&w=900&q=85", 28900, "500 g", "chicken", 1),
    ("Boneless Chicken Breast", "boneless-chicken-breast", "Lean, tender chicken breast fillets, cleaned and ready to cook.", "https://images.unsplash.com/photo-1604908176997-125f25cc6f3d?auto=format&fit=crop&w=900&q=85", 32900, "500 g", "chicken", 2),
    ("Chicken Drumsticks (Tangdi)", "chicken-drumsticks", "Juicy, skinless drumsticks trimmed for grilling, baking, or roasting.", "https://images.unsplash.com/photo-1598103442097-8b74394b95c6?auto=format&fit=crop&w=900&q=85", 31500, "500 g", "chicken", 3),
    ("Chicken Lollipop", "chicken-lollipop", "Frenched chicken winglets, cleaned and ready for crisp starters.", "https://images.unsplash.com/photo-1562967914-608f82629710?auto=format&fit=crop&w=900&q=85", 34500, "500 g", "chicken", 4),
    ("Chicken Keema (Mince)", "chicken-keema", "Finely minced boneless chicken for cutlets, seekh, or keema pav.", "https://images.unsplash.com/photo-1607623814075-e51df1bdc82f?auto=format&fit=crop&w=900&q=85", 33900, "450 g", "chicken", 5),
    ("Chicken Liver", "chicken-liver", "Fresh, cleaned chicken liver, carefully trimmed and chilled. Keep refrigerated at 0–4°C and cook thoroughly.", "", 22900, "500 g", "chicken", 6),
    ("Premium Mutton Curry Cut", "premium-mutton-curry-cut", "Rich, flavourful goat meat with bone, cut for slow-cooked curries.", "https://images.unsplash.com/photo-1607623814075-e51df1bdc82f?auto=format&fit=crop&w=900&q=85", 58900, "500 g", "mutton", 6),
    ("Boneless Mutton Cubes", "boneless-mutton-cubes", "Tender, evenly trimmed boneless goat cuts for biryani and kebabs.", "https://images.unsplash.com/photo-1544025162-d76694265947?auto=format&fit=crop&w=900&q=85", 69900, "500 g", "mutton", 7),
    ("Mutton Keema (Mince)", "mutton-keema", "Freshly ground lean goat mince, zero added fat or water.", "https://images.unsplash.com/photo-1529692236671-f1f6cf9683ba?auto=format&fit=crop&w=900&q=85", 64900, "450 g", "mutton", 8),
    ("Fresh Rohu Steak", "fresh-rohu-steak", "Freshwater Rohu steaks, descaled, gutted, and ready for masala.", "https://images.unsplash.com/photo-1510130387422-82bed34b37e9?auto=format&fit=crop&w=900&q=85", 24900, "500 g", "seafood", 9),
    ("Whole Cleaned Prawns", "whole-cleaned-prawns", "Peeled and deveined coastal prawns, chilled 0–4°C with zero glaze.", "https://images.unsplash.com/photo-1565680018434-b513d5e5fd47?auto=format&fit=crop&w=900&q=85", 39900, "250 g", "seafood", 10),
    ("Seer Fish (Surmai) Steaks", "seer-fish-steaks", "Firm, centre-cut coastal Surmai steaks ideal for tawa fry and curry.", "https://images.unsplash.com/photo-1519708227418-c8fd9a32b7a2?auto=format&fit=crop&w=900&q=85", 64900, "500 g", "seafood", 11),
    ("White Pomfret Curry Cut", "white-pomfret-curry-cut", "Delicate, sweet-fleshed coastal Pomfret, cleaned and sliced fresh.", "https://images.unsplash.com/photo-1534943441045-1009d7cb0bb9?auto=format&fit=crop&w=900&q=85", 54900, "500 g", "seafood", 12),
    ("Farm-Fresh White Eggs", "farm-fresh-white-eggs", "Clean, naturally laid white eggs packed daily from local farms.", "https://images.unsplash.com/photo-1582722872445-44dc5f7e3c8f?auto=format&fit=crop&w=900&q=85", 7900, "6 pcs", "eggs", 13),
    ("Country Eggs (Desi)", "country-eggs", "Nutrient-rich, deep-yolk country eggs, carefully quality checked.", "https://images.unsplash.com/photo-1506976785307-8732e854ad03?auto=format&fit=crop&w=900&q=85", 11900, "6 pcs", "eggs", 14),
    ("Free-Range Brown Eggs", "free-range-brown-eggs", "Pasture-raised brown eggs rich in protein and natural Omega-3.", "https://images.unsplash.com/photo-1569288052389-dac9b01c9c05?auto=format&fit=crop&w=900&q=85", 19900, "12 pcs", "eggs", 15),
]
SEED_MANAGED_PRODUCT_IMAGES = {
    slug: image
    for _, slug, _, image, _, _, _, _ in PRODUCTS
}

WEIGHT_OPTIONS = ("250 g", "500 g", "1 kg", "2 kg")
EGG_PACKS = ("Pack of 6", "Pack of 12", "Pack of 18", "Pack of 30")
CHICKEN_LIVER_PACK_PRICES = {
    "250 g": 11900,
    "500 g": 22900,
    "1 kg": 43900,
    "2 kg": 84900,
}


def _slugify(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.lower())).strip("-")[:120]


def _bootstrap_initial_account(
    db: Session,
    role: str,
    prefix: str,
    default_name: str,
    *,
    reset_existing_password: bool = False,
    password_override: str | None = None,
) -> Literal["unconfigured", "unchanged", "phone_updated", "reset", "created"]:
    if role == "admin":
        return _bootstrap_initial_admin_account(
            db,
            prefix,
            default_name,
            reset_existing_password=reset_existing_password,
            password_override=password_override,
        )

    configured_email = os.getenv(f"{prefix}_EMAIL", "").strip().lower()
    email = configured_email
    phone = os.getenv(f"{prefix}_PHONE", "").strip()
    password = (
        password_override
        if password_override is not None
        else os.getenv(f"{prefix}_PASSWORD", "")
    )
    full_name = os.getenv(f"{prefix}_NAME", default_name).strip()
    if not any((configured_email, phone, password)):
        return "unconfigured"
    if not email:
        if role != "delivery" or not phone:
            raise RuntimeError(f"{prefix}_PHONE must be configured when {prefix}_EMAIL is not set")
        email = f"delivery-{hashlib.sha256(phone.encode()).hexdigest()}@accounts.meatify.invalid"
    if "@" not in email or any(character.isspace() for character in email):
        raise RuntimeError(f"{prefix}_EMAIL must be a valid email address")
    if phone and not re.fullmatch(r"\+?[0-9]{10,15}", phone):
        raise RuntimeError(f"{prefix}_PHONE must contain 10 to 15 digits, optionally starting with +")
    if password and len(password) < 12:
        raise RuntimeError(f"{prefix}_PASSWORD must contain at least 12 characters")
    if not 2 <= len(full_name) <= 120:
        raise RuntimeError(f"{prefix}_NAME must contain between 2 and 120 characters")
    if reset_existing_password and role != "admin":
        raise ValueError("Only the initial Admin password can be reset by this setup command")

    user = db.scalar(
        select(User).where(
            User.phone == phone
            if role == "delivery" and not configured_email
            else User.email == email
        )
    )
    if user is not None:
        if user.role != role or not user.is_active:
            raise RuntimeError(
                f"Configured initial {role} email is already used by an inactive or different-role account"
            )
        phone_changed = False
        if phone:
            phone_owner = db.scalar(
                select(User.id).where(User.phone == phone, User.id != user.id)
            )
            if phone_owner is not None:
                raise RuntimeError(f"{prefix}_PHONE is already assigned to another account")
            if user.phone != phone:
                user.phone = phone
                phone_changed = True
        elif user.phone is None:
            if reset_existing_password:
                raise RuntimeError(f"{prefix}_PHONE is required before resetting an initial staff password")
            logging.getLogger(__name__).warning(
                "%s_PHONE is not configured; this initial staff account cannot use phone login",
                prefix,
            )
        if reset_existing_password:
            if len(password) < 12:
                raise RuntimeError(f"{prefix}_PASSWORD must contain at least 12 characters")
            user.password_hash = hash_password(password)
            user.must_change_password = True
            user.token_version += 1
            return "reset"
        if phone_changed:
            user.token_version += 1
            return "phone_updated"
        return "unchanged"
    if not phone:
        raise RuntimeError(f"{prefix}_PHONE must be configured before creating an initial staff account")
    if len(password) < 12:
        raise RuntimeError(f"{prefix}_PASSWORD must contain at least 12 characters")
    phone_owner = db.scalar(select(User.id).where(User.phone == phone))
    if phone_owner is not None:
        raise RuntimeError(f"{prefix}_PHONE is already assigned to another account")
    db.add(
        User(
            email=email,
            phone=phone,
            password_hash=hash_password(password),
            full_name=full_name,
            role=role,
            must_change_password=True,
        )
    )
    return "created"


def _bootstrap_initial_admin_account(
    db: Session,
    prefix: str,
    default_name: str,
    *,
    reset_existing_password: bool = False,
    password_override: str | None = None,
) -> Literal["unconfigured", "unchanged", "phone_updated", "reset", "created"]:
    phone = os.getenv(f"{prefix}_PHONE", "").strip()
    password = (
        password_override
        if password_override is not None
        else os.getenv(f"{prefix}_PASSWORD", "")
    )
    full_name = os.getenv(f"{prefix}_NAME", default_name).strip()
    if not phone and not password and password_override is None:
        return "unconfigured"
    if not phone:
        raise RuntimeError(f"{prefix}_PHONE must be configured for the initial Admin account")
    if not re.fullmatch(r"\+?[0-9]{10,15}", phone):
        raise RuntimeError(f"{prefix}_PHONE must contain 10 to 15 digits, optionally starting with +")
    if password and len(password) < 12:
        raise RuntimeError(f"{prefix}_PASSWORD must contain at least 12 characters")
    if not 2 <= len(full_name) <= 120:
        raise RuntimeError(f"{prefix}_NAME must contain between 2 and 120 characters")
    if reset_existing_password and len(password) < 12:
        raise RuntimeError(f"{prefix}_PASSWORD must contain at least 12 characters")

    user = db.scalar(select(User).where(User.phone == phone))
    if user is not None:
        if user.role != "admin" or not user.is_active:
            raise RuntimeError(
                f"Configured initial Admin phone is already used by an inactive or different-role account"
            )
        if reset_existing_password:
            user.password_hash = hash_password(password)
            user.must_change_password = True
            user.token_version += 1
            return "reset"
        return "unchanged"

    existing_admins = list(db.scalars(select(User).where(User.role == "admin")).all())
    if existing_admins:
        if len(existing_admins) != 1:
            raise RuntimeError(
                "An Admin already exists with a different phone number; configure an existing "
                "Admin's phone before provisioning another Admin."
            )
        existing_admin = existing_admins[0]
        if not existing_admin.is_active:
            raise RuntimeError(
                "An inactive Admin already exists; refusing to create or modify another Admin."
            )
        if existing_admin.phone is not None:
            raise RuntimeError(
                "An Admin already exists with a different phone number; refusing to create another Admin."
            )
        existing_admin.phone = phone
        existing_admin.token_version += 1
        if reset_existing_password:
            existing_admin.password_hash = hash_password(password)
            existing_admin.must_change_password = True
            return "reset"
        return "phone_updated"

    if len(password) < 12:
        raise RuntimeError(f"{prefix}_PASSWORD must contain at least 12 characters")
    phone_digits = re.sub(r"\D", "", phone)
    internal_email = f"initial-admin-{phone_digits}@accounts.meatify.invalid"
    email_owner = db.scalar(select(User.id).where(User.email == internal_email))
    if email_owner is not None:
        raise RuntimeError(
            "The internal Admin account identifier is already in use; resolve the conflicting "
            "account before provisioning."
        )
    db.add(
        User(
            email=internal_email,
            phone=phone,
            password_hash=hash_password(password),
            full_name=full_name,
            role="admin",
            must_change_password=True,
        )
    )
    return "created"


def _bootstrap_staff_accounts(db: Session) -> None:
    for role, prefix, default_name in (
        ("admin", "MEATIFY_INITIAL_ADMIN", "MEATIFY Initial Administrator"),
        ("delivery", "MEATIFY_INITIAL_DELIVERY", "MEATIFY Initial Delivery Partner"),
    ):
        _bootstrap_initial_account(db, role, prefix, default_name)


def _catalog_definitions() -> list[tuple[str, str, str, str]]:
    definitions: list[tuple[str, str, str, str]] = []

    def add(category: str, subcategory: str, name: str, slug: str) -> None:
        definitions.append((category, subcategory, name, slug))

    chicken = [
        ("Chicken Curry Cut – Small Pieces", "chicken-curry-small-pieces", "Curry Cuts"),
        ("Chicken Curry Cut – Medium Pieces", "chicken-curry-medium-pieces", "Curry Cuts"),
        ("Chicken Curry Cut – Large Pieces", "chicken-curry-large-pieces", "Curry Cuts"),
        ("Chicken Curry Cut – With Skin", "chicken-curry-with-skin", "Curry Cuts"),
        ("Chicken Curry Cut – Without Skin", "chicken-curry-without-skin", "Curry Cuts"),
        ("Chicken Breast Boneless", "boneless-chicken-breast", "Chicken Breast Boneless"),
        ("Chicken Thigh Boneless", "chicken-thigh-boneless", "Boneless Chicken"),
        ("Chicken Boneless Mini Bites", "chicken-boneless-mini-bites", "Boneless Chicken"),
        ("Chicken Boneless Cubes", "chicken-boneless-cubes", "Boneless Chicken"),
        ("Chicken Boneless Strips", "chicken-boneless-strips", "Boneless Chicken"),
        ("Chicken Boneless Tenders", "chicken-boneless-tenders", "Boneless Chicken"),
        ("Chicken Drumsticks", "chicken-drumsticks", "Chicken Drumstick"),
        ("Chicken Wings", "chicken-wings", "Special Chicken Cuts"),
        ("Chicken Leg Pieces", "chicken-leg-pieces", "Special Chicken Cuts"),
        ("Chicken Whole Leg", "chicken-whole-leg", "Special Chicken Cuts"),
        ("Chicken Breast with Bone", "chicken-breast-with-bone", "Special Chicken Cuts"),
        ("Chicken Thigh with Bone", "chicken-thigh-with-bone", "Special Chicken Cuts"),
        ("Chicken Lollipop", "chicken-lollipop", "Chicken Lollipop"),
        ("Chicken Keema", "chicken-keema", "Special Chicken Cuts"),
        ("Chicken Liver", "chicken-liver", "Liver"),
        ("Whole Chicken – With Skin", "whole-chicken-with-skin", "Special Chicken Cuts"),
        ("Whole Chicken – Without Skin", "whole-chicken-without-skin", "Special Chicken Cuts"),
    ]
    for name, slug, subcategory in chicken:
        add("chicken", subcategory, name, slug)

    mutton = [
        ("Mutton Curry Cut – Small Pieces", "mutton-curry-small-pieces", "Mutton Curry Cuts"),
        ("Mutton Curry Cut – Medium Pieces", "mutton-curry-medium-pieces", "Mutton Curry Cuts"),
        ("Mutton Curry Cut – Large Pieces", "mutton-curry-large-pieces", "Mutton Curry Cuts"),
        ("Mutton Curry Cut – With Bone", "mutton-curry-with-bone", "Mutton Curry Cuts"),
        ("Mutton Boneless Curry Cut", "mutton-boneless-curry-cut", "Mutton Curry Cuts"),
        ("Mutton Boneless", "mutton-boneless", "Boneless Mutton"),
        ("Mutton Boneless Cubes", "mutton-boneless-cubes", "Boneless Mutton"),
        ("Mutton Boneless Strips", "mutton-boneless-strips", "Boneless Mutton"),
        ("Mutton Boneless Mini Bites", "mutton-boneless-mini-bites", "Boneless Mutton"),
        ("Mutton Keema", "mutton-keema", "Mutton Kheema"),
        ("Mutton Chops", "mutton-chops", "Special Mutton Cuts"),
        ("Mutton Ribs", "mutton-ribs", "Special Mutton Cuts"),
        ("Mutton Shoulder", "mutton-shoulder", "Special Mutton Cuts"),
        ("Mutton Leg", "mutton-leg", "Special Mutton Cuts"),
        ("Mutton Shanks", "mutton-shanks", "Special Mutton Cuts"),
        ("Mutton Liver", "mutton-liver", "Special Mutton Cuts"),
        ("Mutton Brain", "mutton-brain", "Special Mutton Cuts"),
        ("Mutton Kidney", "mutton-kidney", "Special Mutton Cuts"),
        ("Mutton Paya", "mutton-paya", "Special Mutton Cuts"),
        ("Mutton Boti", "mutton-boti", "Special Mutton Cuts"),
    ]
    for name, slug, subcategory in mutton:
        add("mutton", subcategory, name, slug)

    fish_preparations = {
        "Rohu": ("Whole", "Whole Cleaned", "Curry Cut", "Fillets", "Steaks"),
        "Catla": ("Whole", "Whole Cleaned", "Curry Cut", "Fillets", "Steaks"),
        "Seer Fish": ("Whole Cleaned", "Curry Cut", "Fillets", "Steaks"),
        "Pomfret": ("Whole", "Whole Cleaned", "Curry Cut", "Fillets"),
        "Sardine": ("Whole", "Whole Cleaned", "Curry Cut"),
        "Mackerel": ("Whole", "Whole Cleaned", "Curry Cut", "Fillets"),
        "Tilapia": ("Whole", "Whole Cleaned", "Curry Cut", "Fillets", "Boneless Fish"),
        "Salmon": ("Fillets", "Steaks"),
        "Basa": ("Whole", "Fillets", "Boneless Fish"),
        "Red Snapper": ("Whole", "Whole Cleaned", "Curry Cut", "Fillets", "Steaks"),
    }
    for fish, preparations in fish_preparations.items():
        for preparation in preparations:
            name = fish if preparation == "Whole" else f"{fish} {preparation}"
            slug = f"{fish}-{preparation}".lower().replace(" ", "-")
            add("seafood", "Fish", name, slug)

    seafood_products = [
        ("Fish Fillets", "fish-fillets", "Fish"),
        ("Small Prawns", "small-prawns", "Prawns"),
        ("Medium Prawns", "medium-prawns", "Prawns"),
        ("Large Prawns", "large-prawns", "Prawns"),
        ("Jumbo Prawns", "jumbo-prawns", "Prawns"),
        ("Tiger Prawns", "tiger-prawns", "Prawns"),
        ("White Prawns", "white-prawns", "Prawns"),
        ("Peeled Prawns", "peeled-prawns", "Prawns"),
        ("Deveined Prawns", "deveined-prawns", "Prawns"),
        ("Peeled & Deveined Prawns", "peeled-deveined-prawns", "Prawns"),
        ("Crab – Whole", "crab-whole", "Other Seafood"),
        ("Crab – Cleaned", "crab-cleaned", "Other Seafood"),
        ("Squid – Whole", "squid-whole", "Other Seafood"),
        ("Squid – Cleaned", "squid-cleaned", "Other Seafood"),
        ("Squid Rings", "squid-rings", "Other Seafood"),
        ("Squid Slices", "squid-slices", "Other Seafood"),
        ("Cuttlefish – Whole", "cuttlefish-whole", "Other Seafood"),
        ("Cuttlefish – Cleaned", "cuttlefish-cleaned", "Other Seafood"),
        ("Cuttlefish Rings", "cuttlefish-rings", "Other Seafood"),
        ("Lobster – Whole", "lobster-whole", "Other Seafood"),
        ("Lobster – Cleaned", "lobster-cleaned", "Other Seafood"),
        ("Mussels – Cleaned", "mussels-cleaned", "Other Seafood"),
        ("Clams – Cleaned", "clams-cleaned", "Other Seafood"),
        ("Oysters – Whole", "oysters-whole", "Other Seafood"),
    ]
    for name, slug, subcategory in seafood_products:
        add("seafood", subcategory, name, slug)

    for variety, slug, subcategory in (
        ("Regular Eggs", "farm-fresh-classic-eggs", "Farm Fresh Classic Eggs"),
        ("Country Eggs", "country-eggs-pack", "Country Eggs"),
        ("Brown Eggs", "brown-eggs", "Brown Eggs"),
    ):
        add("eggs", subcategory, variety, slug)
    return definitions


CATALOG_DEFINITIONS = _catalog_definitions()

SERVICE_AREAS = [
    ("560001", "Bangalore GPO / MG Road", 0, 49900),
    ("560002", "KR Market / City Market", 0, 49900),
    ("560003", "Malleswaram", 0, 49900),
    ("560004", "Basavanagudi", 0, 49900),
    ("560005", "Frazer Town / Cox Town", 0, 49900),
    ("560006", "JC Nagar / Benson Town", 0, 49900),
    ("560007", "Austin Town / Victoria Layout", 0, 49900),
    ("560008", "Ulsoor / Halasuru", 0, 49900),
    ("560010", "Rajajinagar", 0, 49900),
    ("560011", "Jayanagar", 0, 49900),
    ("560016", "Ramamurthy Nagar / Dooravani Nagar", 2500, 49900),
    ("560017", "Old Airport Road / HAL", 0, 49900),
    ("560018", "Chamarajpet", 0, 49900),
    ("560020", "Seshadripuram", 0, 49900),
    ("560021", "Srirampuram", 0, 49900),
    ("560022", "Yeshwanthpur", 2500, 49900),
    ("560024", "Hebbal", 2500, 49900),
    ("560025", "Richmond Town / Shanthi Nagar", 0, 49900),
    ("560027", "Wilson Garden / Sampangi Rama Nagar", 0, 49900),
    ("560029", "Tavarekere / Dharmaram College", 0, 49900),
    ("560030", "Adugodi", 0, 49900),
    ("560032", "RT Nagar", 2500, 49900),
    ("560034", "Koramangala", 0, 49900),
    ("560035", "Sarjapur Road / Carmelaram", 2500, 49900),
    ("560036", "KR Puram", 2500, 49900),
    ("560037", "Marathahalli / Kundalahalli", 2500, 49900),
    ("560038", "Indiranagar", 0, 49900),
    ("560040", "Vijayanagar", 2500, 49900),
    ("560041", "Jayanagar 4th & 9th Block", 0, 49900),
    ("560043", "Kalyan Nagar / Banaswadi", 2500, 49900),
    ("560047", "Ejipura / Viveknagar", 0, 49900),
    ("560048", "Mahadevapura / Hoodi", 2500, 49900),
    ("560050", "Banashankari", 2500, 49900),
    ("560052", "Vasanth Nagar / Cunningham Road", 0, 49900),
    ("560054", "Mathikere", 2500, 49900),
    ("560060", "Kengeri", 2500, 49900),
    ("560062", "Kanakapura Road / Konanakunte", 2500, 49900),
    ("560064", "Yelahanka", 2500, 49900),
    ("560066", "Whitefield", 2500, 49900),
    ("560067", "Kadugodi", 2500, 49900),
    ("560068", "Bommanahalli / Madiwala", 0, 49900),
    ("560070", "Padmanabhanagar / Banashankari 2nd Stage", 2500, 49900),
    ("560071", "Domlur", 0, 49900),
    ("560072", "Nagarbhavi", 2500, 49900),
    ("560075", "New Thippasandra", 0, 49900),
    ("560076", "BTM Layout / Bannerghatta Road", 0, 49900),
    ("560077", "Kothanur / Hennur", 2500, 49900),
    ("560078", "JP Nagar", 0, 49900),
    ("560080", "Sadashivanagar", 0, 49900),
    ("560084", "Kacharakanahalli / Lingarajapuram", 2500, 49900),
    ("560085", "Banashankari 3rd Stage", 2500, 49900),
    ("560087", "Varthur", 2500, 49900),
    ("560092", "Sahakarnagar", 2500, 49900),
    ("560093", "CV Raman Nagar", 0, 49900),
    ("560094", "Sanjaynagar", 2500, 49900),
    ("560095", "Koramangala 6th & 8th Block", 0, 49900),
    ("560098", "Rajarajeshwari Nagar", 2500, 49900),
    ("560100", "Electronic City", 2500, 49900),
    ("560102", "HSR Layout", 0, 49900),
    ("560103", "Bellandur", 0, 49900),
]


def seed() -> None:
    with SessionLocal.begin() as db:
        categories_by_slug: dict[str, Category] = {}
        for name, slug, description, order in CATEGORIES:
            category = db.scalar(select(Category).where(Category.slug == slug))
            image_url, image_alt = CATEGORY_IMAGE_DEFAULTS[slug]
            if category is None:
                category = Category(
                    name=name,
                    slug=slug,
                    description=description,
                    image_url=image_url,
                    image_alt=image_alt,
                    sort_order=order,
                )
                db.add(category)
            elif (
                not category.image_url
                or category.image_url == CATEGORY_PLACEHOLDERS[slug]
                or (slug, category.image_url) in LEGACY_CATEGORY_IMAGE_URLS
            ):
                category.image_url = image_url
                category.image_alt = image_alt
            categories_by_slug[slug] = category
        db.flush()
        category_slugs_by_id = {category.id: slug for slug, category in categories_by_slug.items()}

        for name, slug, description, image, price, unit, category_slug, order in PRODUCTS:
            product = db.scalar(select(Product).where(Product.slug == slug))
            default_image = PRODUCT_IMAGE_DEFAULTS.get(slug, "")
            if product is None:
                product = Product(
                    name=name.strip(),
                    slug=slug,
                    description=description,
                    image_url=default_image,
                    price_paise=price,
                    unit_label=unit,
                    category_id=categories_by_slug[category_slug].id,
                    sort_order=order,
                )
                db.add(product)
                db.flush()
                db.add(Inventory(product_id=product.id, on_hand=25, low_stock_threshold=5))
            else:
                product.name = name.strip()
                product.description = description
                product.sort_order = order
                managed_images = {
                    image,
                    SEED_MANAGED_PRODUCT_IMAGES[slug],
                    default_image,
                    "/product-images/white-eggs.jpg",
                } | (
                    LEGACY_MUTTON_PRODUCT_IMAGE_URLS
                    | LEGACY_CHICKEN_PRODUCT_IMAGE_URLS
                    | LEGACY_EGG_PRODUCT_IMAGE_URLS
                )
                if product.image_url in managed_images:
                    product.image_url = default_image
                elif not product.image_url and default_image:
                    product.image_url = default_image
                for product_image in product.images:
                    if product_image.image_url in managed_images:
                        product_image.image_url = default_image
                        product_image.alt_text = name.strip()
                if db.scalar(select(Inventory.id).where(Inventory.product_id == product.id)) is None:
                    db.add(Inventory(product_id=product.id, on_hand=25, low_stock_threshold=5))

        legacy_skus = {
            "Chicken Curry Cut – Medium Pieces": ("chicken-curry-cut", "Curry Cuts", "500 g", "chicken-curry-medium-pieces"),
            "Chicken Breast Boneless": ("boneless-chicken-breast", "Chicken Breast Boneless", "500 g", "boneless-chicken-breast"),
            "Chicken Drumsticks": ("chicken-drumsticks", "Chicken Drumstick", "500 g", "chicken-drumsticks"),
            "Chicken Lollipop": ("chicken-lollipop", "Chicken Lollipop", "500 g", "chicken-lollipop"),
            "Chicken Keema": ("chicken-keema", "Special Chicken Cuts", "450 g", "chicken-keema"),
            "Chicken Liver": ("chicken-liver", "Liver", "500 g", "chicken-liver"),
            "Mutton Curry Cut – With Bone": ("premium-mutton-curry-cut", "Mutton Curry Cuts", "500 g", "mutton-curry-with-bone"),
            "Mutton Boneless Cubes": ("boneless-mutton-cubes", "Boneless Mutton", "500 g", "mutton-boneless-cubes"),
            "Mutton Keema": ("mutton-keema", "Mutton Kheema", "450 g", "mutton-keema"),
            "Rohu Steaks": ("fresh-rohu-steak", "Fish", "500 g", "rohu-steaks"),
            "Peeled & Deveined Prawns": ("whole-cleaned-prawns", "Prawns", "250 g", "peeled-deveined-prawns"),
            "Seer Fish Steaks": ("seer-fish-steaks", "Fish", "500 g", "seer-fish-steaks"),
            "Pomfret Curry Cut": ("white-pomfret-curry-cut", "Fish", "500 g", "pomfret-curry-cut"),
            "Regular Eggs": ("farm-fresh-white-eggs", "Farm Fresh Classic Eggs", "Pack of 6", "farm-fresh-classic-eggs"),
            "Country Eggs": ("country-eggs", "Country Eggs", "Pack of 6", "country-eggs-pack"),
            "Brown Eggs": ("free-range-brown-eggs", "Brown Eggs", "Pack of 12", "brown-eggs"),
        }
        existing_products = {
            product.slug: product
            for product in db.scalars(select(Product)).all()
        }
        order = 100
        for category_slug, subcategory, name, group_slug in CATALOG_DEFINITIONS:
            suffixes = (
                EGG_PACKS
                if category_slug == "eggs"
                else WEIGHT_OPTIONS
            )
            for unit in suffixes:
                legacy = legacy_skus.get(name)
                legacy = legacy if legacy and legacy[2] == unit else None
                existing_legacy = existing_products.get(legacy[0]) if legacy else None
                default_image = PRODUCT_IMAGE_GROUP_DEFAULTS.get(group_slug, "")
                liver_pack_price = (
                    CHICKEN_LIVER_PACK_PRICES.get(unit)
                    if group_slug == "chicken-liver"
                    else None
                )
                if existing_legacy is not None:
                    existing_legacy.name = name
                    existing_legacy.subcategory = legacy[1]
                    existing_legacy.variation_group = legacy[3]
                    managed_images = {
                        default_image,
                        SEED_MANAGED_PRODUCT_IMAGES.get(legacy[0], ""),
                        "/product-images/white-eggs.jpg",
                    } | (
                        LEGACY_MUTTON_PRODUCT_IMAGE_URLS
                        | LEGACY_CHICKEN_PRODUCT_IMAGE_URLS
                        | LEGACY_EGG_PRODUCT_IMAGE_URLS
                    )
                    if (
                        not existing_legacy.image_url
                        or existing_legacy.image_url in managed_images
                    ):
                        existing_legacy.image_url = default_image
                    for product_image in existing_legacy.images:
                        if product_image.image_url in managed_images:
                            product_image.image_url = default_image
                            product_image.alt_text = name
                    existing_legacy.unit_label = (
                        f"Pack of {unit.split()[-1]}"
                        if category_slug == "eggs"
                        else unit
                    )
                    continue
                unit_slug = unit.lower().replace(" ", "-")
                product_slug = f"{group_slug}-{unit_slug}"
                product = db.scalar(select(Product).where(Product.slug == product_slug))
                if product is None:
                    product = Product(
                        category_id=categories_by_slug[category_slug].id,
                        name=name,
                        slug=product_slug,
                        description=(
                            "Fresh, cleaned chicken liver, carefully trimmed and chilled. "
                            "Keep refrigerated at 0–4°C and cook thoroughly."
                            if group_slug == "chicken-liver"
                            else ""
                        ),
                        image_url=default_image,
                        subcategory=subcategory,
                        variation_group=group_slug,
                        price_paise=liver_pack_price or 0,
                        unit_label=unit,
                        is_active=liver_pack_price is not None,
                        sort_order=order,
                    )
                    db.add(product)
                    db.flush()
                    db.add(Inventory(
                        product_id=product.id,
                        on_hand=25 if liver_pack_price is not None else 0,
                        low_stock_threshold=5,
                    ))
                    existing_products[product_slug] = product
                else:
                    if name == "Regular Eggs" and product.name == "Farm Fresh Classic Eggs":
                        product.name = name
                    if default_image and product.image_url in LEGACY_CHICKEN_PRODUCT_IMAGE_URLS:
                        product.image_url = default_image
                    elif not product.image_url and default_image:
                        product.image_url = default_image
                order += 1

        for legacy_slug, subcategory, _, variation_group in legacy_skus.values():
            product = existing_products.get(legacy_slug)
            if product is not None:
                product.subcategory = product.subcategory or subcategory
                product.variation_group = product.variation_group or variation_group

        db.flush()
        subcategories_by_key: dict[tuple[int, str], Subcategory] = {}
        for product in db.scalars(select(Product).where(Product.subcategory != "")).all():
            key = (product.category_id, product.subcategory)
            category_slug = category_slugs_by_id.get(product.category_id, "")
            category_default = CATEGORY_IMAGE_DEFAULTS.get(category_slug, ("", ""))
            image_url, image_alt = SUBCATEGORY_IMAGE_DEFAULTS.get(
                (category_slug, product.subcategory),
                category_default,
            )
            subcategory = subcategories_by_key.get(key)
            if subcategory is None:
                subcategory = db.scalar(
                    select(Subcategory).where(
                        Subcategory.category_id == product.category_id,
                        Subcategory.name == product.subcategory,
                    )
                )
            if subcategory is None:
                subcategory = Subcategory(
                    category_id=product.category_id,
                    name=product.subcategory,
                    slug=_slugify(product.subcategory),
                    image_url=image_url,
                    image_alt=image_alt,
                    sort_order=len(subcategories_by_key),
                )
                db.add(subcategory)
                subcategories_by_key[key] = subcategory
            else:
                subcategories_by_key[key] = subcategory
                if (
                    not subcategory.image_url
                    or subcategory.image_url.startswith("/placeholders/")
                    or (
                        category_slug,
                        product.subcategory,
                        subcategory.image_url,
                    ) in LEGACY_SUBCATEGORY_IMAGE_URLS
                    or (
                        category_slug == "chicken"
                        and product.subcategory == "Boneless Chicken"
                        and subcategory.image_url == "/product-images/chicken-breast.jpg"
                    )
                    or (
                        category_slug == "chicken"
                        and product.subcategory == "Curry Cuts"
                        and subcategory.image_url == "/product-images/chicken-pieces.jpg"
                    )
                    or (
                        category_slug == "chicken"
                        and product.subcategory == "Special Chicken Cuts"
                        and subcategory.image_url == "/product-images/chicken-drumsticks.jpg"
                    )
                    or (
                        category_slug == "seafood"
                        and product.subcategory == "Fish"
                        and subcategory.image_url == "/product-images/pomfret.png"
                    )
                    or (
                        category_slug == "mutton"
                        and product.subcategory == "Boneless Mutton"
                        and subcategory.image_url == image_url
                        and subcategory.image_alt == "Fresh raw boneless lamb slices"
                    )
                ):
                    subcategory.image_url = image_url
                    subcategory.image_alt = image_alt
            product.subcategory_entry = subcategory
        db.flush()

        _bootstrap_staff_accounts(db)

        for pincode, area, fee, minimum in SERVICE_AREAS:
            service_area = db.scalar(
                select(ServiceablePincode).where(ServiceablePincode.pincode == pincode)
            )
            if service_area is None:
                db.add(ServiceablePincode(
                    pincode=pincode,
                    area=area,
                    delivery_fee_paise=fee,
                    minimum_order_paise=0,
                ))
            else:
                service_area.minimum_order_paise = 0


if __name__ == "__main__":
    seed()
    print("MEATIFY starter catalog and Bangalore service areas are ready.")
