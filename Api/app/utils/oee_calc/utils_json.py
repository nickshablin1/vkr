import json

from config import settings


def _dump_json(data: object, filename: str) -> None:
    path = settings.paths.TEMP_DIR / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
