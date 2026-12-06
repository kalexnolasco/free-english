"""Write the whole course as static files, the same answers the API gives, for the Android app.

    uv run python tools/app/snapshot.py apps/web/dist-app/curso

Every course GET of the API (course.py) becomes a file under the target: /curriculum -> curriculum.json,
/lessons -> lessons.json, /lessons/<id> -> lessons/<id>.json, /pictograms -> pictograms.json and each drawing as
pictograms/<name>.svg. The web built with PUBLIC_COURSE_URL=/curso reads these instead of the API (scripts/course.ts),
so the app needs no connection. The answers come from the real router, so they never drift from the API.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from free_english_api.course import router


def main(target: Path) -> None:
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    def get(path: str):
        reply = client.get(path)
        reply.raise_for_status()
        return reply

    def write(name: str, data) -> None:
        out = target / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))

    write("curriculum.json", get("/curriculum").json())
    lessons = get("/lessons").json()
    write("lessons.json", lessons)
    for lesson in lessons:
        write(f"lessons/{lesson['id']}.json", get(f"/lessons/{lesson['id']}").json())
    catalogue = get("/pictograms").json()
    write("pictograms.json", catalogue)
    (target / "pictograms").mkdir(parents=True, exist_ok=True)
    for name in catalogue:
        (target / "pictograms" / f"{name}.svg").write_bytes(get(f"/pictograms/{name}.svg").content)
    print(f"{len(lessons)} lessons and {len(catalogue)} drawings in {target}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
