from fastapi import HTTPException, status
from app.models.commerce import Dish
from app.models.user import UserProfile

_ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "egg": "egg",
    "eggs": "egg",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "shellfish": "shellfish",
}


def normalize_allergen(value: str) -> str:
    cleaned = value.strip().lower().replace("-", "_")
    return _ALLERGEN_ALIASES.get(cleaned, cleaned.replace(" ", "_"))


def validate_dish_safety(dish: Dish, profile: UserProfile | None) -> None:
    """Validate dish dietary compatibility and allergen safety against user profile."""
    if dish.price is None or dish.price <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dish '{dish.name}' has an invalid price.",
        )

    if not dish.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dish '{dish.name}' is currently unavailable.",
        )

    # Missing allergen/ingredient metadata must NEVER be assumed safe.
    if dish.allergens is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Dish '{dish.name}' is missing allergen/ingredient information "
                "and cannot be verified as safe."
            ),
        )

    if profile is None:
        return

    diet = (profile.diet_preference or "veg").lower()
    if diet == "veg" and dish.veg_type != "veg":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Dietary conflict: '{dish.name}' is '{dish.veg_type}', "
                "which conflicts with your Vegetarian preference."
            ),
        )
    if diet == "jain" and (dish.veg_type != "veg" or not dish.jain_friendly):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Dietary conflict: '{dish.name}' is not Jain-friendly."
            ),
        )
    if diet == "eggetarian" and dish.veg_type not in ("veg", "egg"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Dietary conflict: '{dish.name}' is '{dish.veg_type}', "
                "which conflicts with your Eggetarian preference."
            ),
        )

    user_allergens = {
        normalize_allergen(a) for a in (profile.allergens or []) if a.strip()
    }
    dish_allergens = {
        normalize_allergen(a) for a in dish.allergens if isinstance(a, str) and a.strip()
    }
    conflicts = sorted(user_allergens & dish_allergens)
    if conflicts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Allergen conflict: '{dish.name}' contains "
                f"{', '.join(conflicts)}, which is in your excluded allergens."
            ),
        )


def resolve_effective_budget(
    profile_budget: int | None, request_budget: int | None = None
) -> int | None:
    """Return the strictest positive budget limit from user profile and request."""
    candidates = [
        b for b in (profile_budget, request_budget) if isinstance(b, int) and b > 0
    ]
    return min(candidates) if candidates else None


def validate_budget(
    total: int,
    budget_limit: int | None,
    *,
    allow_over_budget: bool = False,
) -> None:
    """Ensure the complete payable total (subtotal + delivery + taxes) fits budget."""
    if (
        budget_limit is not None
        and budget_limit > 0
        and not allow_over_budget
        and total > budget_limit
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Budget exceeded: complete payable total ₹{total} "
                f"(including delivery fee and taxes) exceeds your budget of ₹{budget_limit}. "
                "Please ask the user before proceeding or choose a lower-priced item."
            ),
        )
