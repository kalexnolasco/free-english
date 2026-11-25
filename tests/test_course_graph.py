"""content/course-graph.json and content/references.json point only at lessons and concepts that exist."""

import json
from pathlib import Path

from free_english_api.content import load_lessons

CONTENT = Path(__file__).resolve().parents[1] / "content"
GRAPH = json.loads((CONTENT / "course-graph.json").read_text(encoding="utf-8"))
REFS = json.loads((CONTENT / "references.json").read_text(encoding="utf-8"))
LESSONS = {lesson.id: lesson for lesson in load_lessons(CONTENT)}


def test_every_lesson_is_in_the_graph():
    assert set(GRAPH["lessons"]) == set(LESSONS)


def test_edges_point_at_known_nodes():
    concepts = set(GRAPH["concepts"])
    for lid, info in GRAPH["lessons"].items():
        assert set(info["requires"]) <= set(LESSONS), lid
        assert set(info["teaches"]) | set(info["uses"]) <= concepts, lid
        assert all(c["kind"] in GRAPH["kinds"] for c in GRAPH["concepts"].values())


def test_each_concept_is_taught_once_and_used_only_after():
    taught = {}
    for lid, info in GRAPH["lessons"].items():
        for cid in info["teaches"]:
            assert cid not in taught, f"{cid} taught twice"
            taught[cid] = LESSONS[lid].order
    assert set(taught) == set(GRAPH["concepts"]), "a concept no lesson teaches"
    for lid, info in GRAPH["lessons"].items():
        for cid in info["uses"]:
            assert taught[cid] < LESSONS[lid].order, f"{lid} uses {cid} before it is taught"
        for req in info["requires"]:
            assert LESSONS[req].order < LESSONS[lid].order, f"{lid} requires a later lesson"


def test_every_lesson_has_references():
    assert set(REFS["lessons"]) == set(LESSONS)
    for lid, ref in REFS["lessons"].items():
        assert ref["cefr"] and ref["inventory"], lid
    assert all(s["url"].startswith("https://") for s in REFS["sources"])
