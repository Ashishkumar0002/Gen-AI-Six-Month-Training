"""Optional CLI batch export. Uses one Azure request per product."""
import argparse
import json
from pathlib import Path
from copywriter import batch_listings, create_client, get_settings, load_products, friendly_error

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", action="store_true", help="Accept Azure model usage for this batch.")
    args = parser.parse_args()
    if not args.confirm:
        print("No model requests made. Add --confirm when ready to use your Azure quota.")
        return 0
    path = Path(__file__).parent / "output" / "listings.json"
    if path.exists():
        print("Existing output/listings.json preserved. Rename it before exporting again.")
        return 1
    try:
        settings = get_settings()
        client = create_client(settings)
        results, total = batch_listings(client, settings["deployment"], load_products())
        path.parent.mkdir(exist_ok=True)
        # Refuse to overwrite an earlier export automatically.
        with path.open("x", encoding="utf-8") as file:
            json.dump(results, file, indent=2, ensure_ascii=False)
        print(f"Saved {len(results)} items; {total} tokens.")
        return 0
    except FileExistsError:
        print("Existing output/listings.json preserved. Rename it before exporting again.")
        return 1
    except Exception as exc:
        print(friendly_error(exc))
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
