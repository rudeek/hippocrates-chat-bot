import os
import requests

BASE_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


def make_payload(prefix: str) -> dict:
    return {
        "page": f"{prefix}_page",
        "title": f"{prefix} Заголовок",
        "context": f"{prefix} Тестовое описание аптечной услуги для проверки API.",
        "page_vector": [0.1] * 768,
        "title_vector": [0.2] * 768,
        "context_vector": [0.3] * 768,
    }


def test_get_all_pages():
    response = requests.get(f"{BASE_URL}/hippocrates_data/")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0, "База данных пуста — сначала запустите localdb.py и embedding.py"


def test_add_and_get_page_by_id():
    payload = make_payload("CreateTest")
    post_resp = requests.post(f"{BASE_URL}/hippocrates_data/", json=payload)
    assert post_resp.status_code == 201
    new_id = post_resp.json()["id"]

    try:
        get_resp = requests.get(f"{BASE_URL}/hippocrates_data/{new_id}")
        assert get_resp.status_code == 200
        record = get_resp.json()
        assert record["title"] == payload["title"]
        assert record["context"] == payload["context"]
    finally:
        requests.delete(f"{BASE_URL}/hippocrates_data/{new_id}")


def test_reject_empty_fields():
    bad_payload = make_payload("Empty")
    bad_payload["title"] = "   "
    response = requests.post(f"{BASE_URL}/hippocrates_data/", json=bad_payload)
    assert response.status_code == 400


def test_update_page():
    payload = make_payload("BeforeUpdate")
    post_resp = requests.post(f"{BASE_URL}/hippocrates_data/", json=payload)
    assert post_resp.status_code == 201
    page_id = post_resp.json()["id"]

    try:
        updated_payload = make_payload("AfterUpdate")
        put_resp = requests.put(f"{BASE_URL}/hippocrates_data/{page_id}", json=updated_payload)
        assert put_resp.status_code == 200

        get_resp = requests.get(f"{BASE_URL}/hippocrates_data/{page_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["title"] == updated_payload["title"]
    finally:
        requests.delete(f"{BASE_URL}/hippocrates_data/{page_id}")


def test_delete_page_and_verify_404():
    payload = make_payload("DeleteTest")
    post_resp = requests.post(f"{BASE_URL}/hippocrates_data/", json=payload)
    assert post_resp.status_code == 201
    page_id = post_resp.json()["id"]

    del_resp = requests.delete(f"{BASE_URL}/hippocrates_data/{page_id}")
    assert del_resp.status_code == 200

    get_resp = requests.get(f"{BASE_URL}/hippocrates_data/{page_id}")
    assert get_resp.status_code == 404


def test_get_nonexistent_id_returns_404():
    response = requests.get(f"{BASE_URL}/hippocrates_data/9999999")
    assert response.status_code == 404


def test_career_search_and_rag_answer():
    # 1. Проверяем, что векторный поиск находит загруженный career.md
    search_resp = requests.get(
        f"{BASE_URL}/hippocrates_data/search",
        params={"query": "вакансии фармацевт карьера Академия Hippocrates", "limit": 5},
    )
    assert search_resp.status_code == 200
    chunks = search_resp.json()
    assert len(chunks) > 0, "Поиск не нашёл разделов по карьере — проверьте запуск localdb.py и embedding.py"

    # 2. Проверяем ответ чат-бота с историей сообщений
    answer_resp = requests.post(
        f"{BASE_URL}/hippocrates_data/answer",
        json=["Какие карьерные возможности и вакансии есть в сети аптек Hippocrates?"],
        timeout=90,
    )
    assert answer_resp.status_code == 200
    body = answer_resp.json()
    assert "answer" in body
    assert len(body["answer"].strip()) > 15
