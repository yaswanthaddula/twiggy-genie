"""CLI script to import the official Twiggy Genie dataset."""
import sys
from app.database import SessionLocal
from app.services.dataset_importer import import_dataset


def main() -> int:
    dataset_dir = sys.argv[1] if len(sys.argv) > 1 else None
    db = SessionLocal()
    try:
        summary = import_dataset(db, dataset_dir=dataset_dir)
    finally:
        db.close()

    print(
        f"Restaurants -> imported={summary.restaurants_imported}, "
        f"skipped={summary.restaurants_skipped}, failed={summary.restaurants_failed}"
    )
    print(
        f"Dishes      -> imported={summary.dishes_imported}, "
        f"skipped={summary.dishes_skipped}, failed={summary.dishes_failed}"
    )
    if summary.errors:
        print("Errors:")
        for err in summary.errors[:20]:
            print(" -", err)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
