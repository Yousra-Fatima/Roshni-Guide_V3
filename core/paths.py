"""Single place that knows where data files live."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SCHEMA_DIR = DATA_DIR / "schemas"
TARIFF_PATH = DATA_DIR / "tariff_data.json"
PRICES_PATH = DATA_DIR / "equipment_prices.json"
APPLIANCES_PATH = DATA_DIR / "appliance_database.json"
