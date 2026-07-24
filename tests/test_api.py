from __future__ import annotations


def load_demo(client):
    response = client.post("/api/demo")
    assert response.status_code == 201
    return response.json()


def test_learning_loop(client):
    document = load_demo(client)
    assert document["title"].startswith("Scaled Dot-Product")
    assert len(document["chapters"]) >= 4

    chapter_id = document["chapters"][2]["id"]
    chapter = client.get(f"/api/chapters/{chapter_id}").json()
    assert chapter["chunks"]
    assert chapter["objectives"]

    qa = client.post(
        "/api/qa",
        json={
            "document_id": document["id"],
            "question": "Why divide the dot product by sqrt(d_k)?",
        },
    )
    assert qa.status_code == 200
    answer = qa.json()
    assert answer["evidence"]
    assert answer["evidence_status"] in {"原文明确说明", "根据原文推导"}

    quiz = client.get(f"/api/chapters/{chapter_id}/quiz").json()
    assert len(quiz) == 3
    submission = client.post(
        "/api/quiz/submit",
        json={
            "question_id": quiz[0]["id"],
            "answer": "Attention uses query, key and value with softmax weights.",
        },
    )
    assert submission.status_code == 201
    assert submission.json()["status"] in {"weak", "recalled", "understood"}

    report = client.get(f"/api/documents/{document['id']}/report")
    assert report.status_code == 200
    assert report.json()["questions_attempted"] == 1


def test_markdown_upload_and_unknown_evidence(client):
    response = client.post(
        "/api/documents/upload",
        files={
            "file": (
                "mini.md",
                b"# Demo\n\n## Method\n\nA deterministic parser keeps citations.",
                "text/markdown",
            )
        },
    )
    assert response.status_code == 201
    document = response.json()
    qa = client.post(
        "/api/qa",
        json={
            "document_id": document["id"],
            "question": "What is the GPU benchmark result?",
        },
    ).json()
    assert qa["evidence_status"] == "原文未提供"


def test_rejects_unsupported_upload(client):
    response = client.post(
        "/api/documents/upload",
        files={"file": ("image.png", b"not an image", "image/png")},
    )
    assert response.status_code == 415



def test_rejects_private_web_address(client):
    response = client.post(
        "/api/documents/import-url",
        json={"url": "http://127.0.0.1/private"},
    )
    assert response.status_code == 400
