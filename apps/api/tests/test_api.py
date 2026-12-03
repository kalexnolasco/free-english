from free_english_api import __version__


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_list_lessons_includes_greetings(client):
    response = client.get("/lessons")
    assert response.status_code == 200
    lessons = response.json()
    greetings = next(lesson for lesson in lessons if lesson["id"] == "a1-greetings")
    assert greetings == {
        "id": "a1-greetings",
        "title": "Greetings",
        "level": "A1",
        "order": 1,
        "summary": "Saluda, despídete, di cómo te llamas y pregunta «¿cómo estás?».",
    }


def test_list_lessons_filters_by_level(client):
    assert all(lesson["level"] == "A1" for lesson in client.get("/lessons", params={"level": "A1"}).json())
    assert all(lesson["level"] == "B2" for lesson in client.get("/lessons", params={"level": "B2"}).json())
    assert client.get("/lessons", params={"level": "C9"}).status_code == 422


def test_get_lesson(client):
    lesson = client.get("/lessons/a1-greetings").json()
    assert lesson["body"].startswith("# Greetings")
    assert {item["term"] for item in lesson["vocabulary"]} >= {"hello", "goodbye"}
    assert lesson["license"] == "CC-BY-SA-4.0"


def test_get_missing_lesson(client):
    assert client.get("/lessons/a1-nope").status_code == 404


def test_schedule_new_card(client):
    response = client.post("/reviews/schedule", json={"rating": 3, "reviewed_at": "2026-01-01T09:00:00Z"})
    assert response.status_code == 200
    card = response.json()
    assert card["reps"] == 1
    assert card["due"].startswith("2026-01-04T09:00:00")


def test_schedule_rejects_naive_time_and_bad_rating(client):
    assert client.post("/reviews/schedule", json={"rating": 3, "reviewed_at": "2026-01-01T09:00:00"}).status_code == 422
    assert client.post("/reviews/schedule", json={"rating": 5}).status_code == 422


def test_lesson_page_has_html_audio_and_next(client):
    lesson = client.get("/lessons/a1-greetings").json()
    assert "<h2>" in lesson["body_html"] and "<script" not in lesson["body_html"]
    assert set(lesson["audio"]) <= {"us", "uk"}
    texts = {text for item in lesson["vocabulary"] for text in (item["term"], item.get("example")) if text}
    assert all(set(files) <= texts for files in lesson["audio"].values())
    assert lesson["next"]["id"] == "a1-numbers"


def test_curriculum_marks_written_lessons(client):
    entries = client.get("/curriculum").json()
    assert [entry["id"] for entry in entries] == sorted(entry["id"] for entry in entries)
    first = entries[0]
    assert first["lesson"] == "a1-greetings" and first["written"] and first["level"] == "A1"


def test_pictograms(client):
    catalogue = client.get("/pictograms").json()
    assert catalogue["hello"]["es"] == "hola"
    svg = client.get("/pictograms/hello.svg")
    assert svg.status_code == 200 and svg.headers["content-type"].startswith("image/svg+xml")
    assert client.get("/pictograms/nope.svg").status_code == 404
    assert client.get("/pictograms/..%2Fsecret.svg").status_code in (404, 422)
