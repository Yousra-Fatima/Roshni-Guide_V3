"""Write every UI string side by side (key, one column per language) for a translator.

    python scripts/export_translations.py > translations.csv
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import i18n  # noqa: E402

langs = list(i18n.CATALOGS)
writer = csv.writer(sys.stdout)
writer.writerow(["key", *langs])
for key in i18n.CATALOGS[i18n.DEFAULT_LANGUAGE]:
    writer.writerow([key, *(i18n.CATALOGS[lang].get(key, "") for lang in langs)])
