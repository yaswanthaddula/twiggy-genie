from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.commerce import Dish, Restaurant

DEFAULT_DATASET_DIR = (
    Path(__file__).resolve().parents[3] / "data" / "twiggy_genie_v1"
)


class RestaurantImportSchema(BaseModel):
    """Validation schema for official restaurant records."""

    id: str = Field(..., min_length=1, max_length=16)
    name: str = Field(..., min_length=1, max_length=200)
    city: str = Field(..., min_length=1, max_length=100)
    cuisine: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    lat: float
    lng: float
    rating: float = Field(..., ge=0.0, le=5.0)
    open_hours: str = Field(default="", max_length=50)
    is_open: bool
    price_band: int = Field(..., ge=1, le=4)

    @field_validator("id", "name", "city", "cuisine")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned


class DishImportSchema(BaseModel):
    """Validation schema for official dish records."""

    id: str = Field(..., min_length=1, max_length=16)
    restaurant_id: str = Field(..., min_length=1, max_length=16)
    name: str = Field(..., min_length=1, max_length=200)
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(..., ge=0, le=5)
    allergens: list[str] | None = None
    price: int = Field(..., gt=0)
    prep_minutes: int = Field(..., ge=0)
    rating: float = Field(..., ge=0.0, le=5.0)

    @field_validator("id", "restaurant_id", "name")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned


@dataclass
class ImportSummary:
    """Summary of dataset import results."""

    restaurants_imported: int = 0
    restaurants_skipped: int = 0
    restaurants_failed: int = 0
    dishes_imported: int = 0
    dishes_skipped: int = 0
    dishes_failed: int = 0
    errors: list[str] = field(default_factory=list)


def import_dataset(
    db: Session,
    dataset_dir: Path | str | None = None,
) -> ImportSummary:
    """Import restaurants.json and dishes.json into the database without duplicates."""
    base_dir = Path(dataset_dir) if dataset_dir else DEFAULT_DATASET_DIR
    restaurants_file = base_dir / "restaurants.json"
    dishes_file = base_dir / "dishes.json"

    if not restaurants_file.exists():
        raise FileNotFoundError(f"Missing dataset file: {restaurants_file}")
    if not dishes_file.exists():
        raise FileNotFoundError(f"Missing dataset file: {dishes_file}")

    with open(restaurants_file, "r", encoding="utf-8") as f:
        raw_restaurants = json.load(f)
    with open(dishes_file, "r", encoding="utf-8") as f:
        raw_dishes = json.load(f)

    summary = ImportSummary()
    existing_restaurant_ids = set(db.scalars(select(Restaurant.id)).all())

    for idx, raw in enumerate(raw_restaurants):
        try:
            record = RestaurantImportSchema.model_validate(raw)
        except ValidationError as exc:
            summary.restaurants_failed += 1
            summary.errors.append(f"Restaurant[{idx}] invalid: {exc.errors()[0]['msg']}")
            continue

        if record.id in existing_restaurant_ids:
            summary.restaurants_skipped += 1
            continue

        db.add(
            Restaurant(
                id=record.id,
                name=record.name,
                city=record.city,
                cuisine=record.cuisine,
                description=record.description,
                lat=record.lat,
                lng=record.lng,
                rating=record.rating,
                open_hours=record.open_hours,
                is_open=record.is_open,
                price_band=record.price_band,
            )
        )
        existing_restaurant_ids.add(record.id)
        summary.restaurants_imported += 1

    db.flush()

    existing_dish_ids = set(db.scalars(select(Dish.id)).all())
    for idx, raw in enumerate(raw_dishes):
        try:
            record = DishImportSchema.model_validate(raw)
        except ValidationError as exc:
            summary.dishes_failed += 1
            summary.errors.append(f"Dish[{idx}] invalid: {exc.errors()[0]['msg']}")
            continue

        if record.restaurant_id not in existing_restaurant_ids:
            summary.dishes_failed += 1
            summary.errors.append(
                f"Dish[{record.id}] references unknown restaurant_id '{record.restaurant_id}'"
            )
            continue

        if record.id in existing_dish_ids:
            summary.dishes_skipped += 1
            continue

        db.add(
            Dish(
                id=record.id,
                restaurant_id=record.restaurant_id,
                name=record.name,
                veg_type=record.veg_type,
                jain_friendly=record.jain_friendly,
                spice_level=record.spice_level,
                allergens=record.allergens,
                price=record.price,
                prep_minutes=record.prep_minutes,
                rating=record.rating,
                is_available=True,
            )
        )
        existing_dish_ids.add(record.id)
        summary.dishes_imported += 1

    db.commit()
    return summary
