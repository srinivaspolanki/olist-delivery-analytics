"""Step 1: download the Olist dataset from Kaggle and check that it is complete.

Source : https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
Licence: CC BY-NC-SA 4.0 (non-commercial use, credit Olist)
"""
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
ZIP = RAW / "brazilian-ecommerce.zip"

EXPECTED = {
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
}


def download() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    if all((RAW / name).exists() for name in EXPECTED):
        print("All 9 files are already here, so the download was skipped.")
        return
    if not ZIP.exists():
        print("Downloading the dataset from Kaggle ...")
        request = urllib.request.Request(URL, headers={"User-Agent": "python-urllib"})
        partial = ZIP.with_suffix(".part")
        with urllib.request.urlopen(request, timeout=120) as response, open(partial, "wb") as out:
            shutil.copyfileobj(response, out)
        partial.replace(ZIP)
    print(f"Zip size: {ZIP.stat().st_size / 1e6:.1f} MB")

    with zipfile.ZipFile(ZIP) as archive:
        damaged = archive.testzip()
        if damaged:
            sys.exit(f"The zip is damaged at {damaged}. Delete it and run this again.")
        names = set(archive.namelist())
        if names != EXPECTED:
            sys.exit(f"Unexpected zip contents. Missing: {EXPECTED - names}. Extra: {names - EXPECTED}")
        archive.extractall(RAW)
    print("Extracted all 9 files.")


if __name__ == "__main__":
    download()
    for name in sorted(EXPECTED):
        print(f"  {name:<42} {(RAW / name).stat().st_size / 1e6:7.2f} MB")
