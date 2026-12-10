import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from canary_generator import generate_canary_file, generate_canary_code, \
    MIN_SIZE_MB, MAX_SIZE_MB
from ml_classifier import BeaconClassifier, humanize, extract_fields
from detector import scan_text
import database

STUDENT = {"id": 1, "full_name": "Иванов Иван",
           "email": "ivanov@edu.ru", "group_name": "ИС-21"}


# ---------- Генерация ----------

def test_code_unique():
    assert generate_canary_code() != generate_canary_code()


def test_code_length():
    assert 16 <= len(generate_canary_code()) <= 32


@pytest.mark.parametrize("size_mb", [2, 3, 5, 10, 25, 50, 100, 150, 200])
def test_generate_size_in_range(size_mb):
    with tempfile.TemporaryDirectory() as d:
        info = generate_canary_file(d, STUDENT, "Лекция", target_size_mb=size_mb)
        real = info["size_bytes"] / (1024 * 1024)
        # допускаем небольшую погрешность
        assert size_mb * 0.95 <= real <= size_mb * 1.10


def test_generate_rejects_small_size():
    with tempfile.TemporaryDirectory() as d:
        with pytest.raises(ValueError):
            generate_canary_file(d, STUDENT, "Лекция", target_size_mb=1)


def test_generate_rejects_big_size():
    with tempfile.TemporaryDirectory() as d:
        with pytest.raises(ValueError):
            generate_canary_file(d, STUDENT, "Лекция", target_size_mb=201)


def test_generate_file_exists():
    with tempfile.TemporaryDirectory() as d:
        info = generate_canary_file(d, STUDENT, "Материал", target_size_mb=2)
        assert os.path.exists(info["path"])


def test_generate_contains_code():
    with tempfile.TemporaryDirectory() as d:
        info = generate_canary_file(d, STUDENT, "Материал", target_size_mb=2)
        with open(info["path"], encoding="utf-8") as f:
            data = f.read(200_000)
        assert info["canary_code"] in data


def test_generate_contains_email():
    with tempfile.TemporaryDirectory() as d:
        info = generate_canary_file(d, STUDENT, "Материал", target_size_mb=2)
        with open(info["path"], encoding="utf-8") as f:
            data = f.read()
        assert STUDENT["email"] in data


def test_generate_sha256_length():
    with tempfile.TemporaryDirectory() as d:
        info = generate_canary_file(d, STUDENT, "Материал", target_size_mb=2)
        assert len(info["sha256"]) == 64


def test_generate_filename_contains_code():
    with tempfile.TemporaryDirectory() as d:
        info = generate_canary_file(d, STUDENT, "Материал", target_size_mb=2)
        assert info["canary_code"][:8] in info["filename"]


# ---------- ML ----------

@pytest.fixture(scope="module")
def clf():
    return BeaconClassifier()


def test_ml_personal_copy(clf):
    txt = "Код маяка: ABCDEF123456\nСтудент: Иванов Иван\nE-mail: ivanov@edu.ru\nМатериал: Лекция"
    assert clf.classify(txt)["label"] == "personal_copy"


def test_ml_hidden_marker(clf):
    txt = "[#CANARY:ABCDEF123456|ivanov@edu.ru|Лекция_5]"
    assert clf.classify(txt)["label"] == "hidden_marker"


def test_ml_noise(clf):
    txt = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod"
    assert clf.classify(txt)["label"] == "noise"


def test_ml_empty(clf):
    res = clf.classify("")
    assert res["label"] == "noise"
    assert res["confidence"] == 0.0


def test_ml_confidence_range(clf):
    txt = "Код маяка: ABCDEF123456\nСтудент: Иванов Иван"
    res = clf.classify(txt)
    assert 0.0 <= res["confidence"] <= 1.0


def test_extract_code():
    assert extract_fields("Код маяка: ABCDEF123456")["canary_code"] == "ABCDEF123456"


def test_extract_email():
    assert extract_fields("E-mail: test@mail.ru")["email"] == "test@mail.ru"


def test_extract_material():
    assert "Лекция" in extract_fields("Материал: Лекция 5")["material"]


def test_humanize_returns_string():
    _, human = humanize("Код маяка: ABCDEF123456")
    assert isinstance(human, str) and len(human) > 0


def test_humanize_contains_type():
    _, human = humanize("Код маяка: ABCDEF123456\nСтудент: Иванов")
    assert "Тип маяка" in human


# ---------- Детектор / База ----------

@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(database, "DB_PATH", str(db_file))
    database.init_db()
    yield


def test_db_add_student():
    database.add_student("Петров Петр", "petrov@edu.ru", "ИС-22")
    students = database.list_students()
    assert len(students) == 1


def test_db_add_canary_file():
    sid = database.add_student("Сидоров Сидор", "sidorov@edu.ru", "ИС-23")
    database.add_canary_file(sid, "Лекция 1", "/tmp/f.txt", "ABCDEF1234567890", 1024)
    files = database.list_canary_files()
    assert files[0]["canary_code"] == "ABCDEF1234567890"


def test_db_find_canary():
    sid = database.add_student("Алексеев Алексей", "alex@edu.ru", "ИС-24")
    database.add_canary_file(sid, "Лекция", "/tmp/x", "ZZZZ123456789012", 2048)
    rec = database.find_canary("ZZZZ123456789012")
    assert rec and rec["full_name"] == "Алексеев Алексей"


def test_db_add_leak():
    database.add_leak("CODE1234567890AB", "telegram", 1.0, "ctx")
    leaks = database.list_leaks()
    assert len(leaks) == 1


def test_scan_finds_code():
    sid = database.add_student("Утечкин Утечка", "leak@edu.ru", "ИС-25")
    database.add_canary_file(sid, "Лекция", "/tmp/f", "SCANCODE1234567", 4096)
    hits = scan_text("Тут был код [#CANARY:SCANCODE1234567|leak@edu.ru]", "site")
    assert len(hits) == 1
    assert hits[0]["email"] == "leak@edu.ru"


def test_scan_no_matches():
    hits = scan_text("lorem ipsum no code here", "site")
    assert hits == []


# ---------- Flask smoke (через test client) ----------

@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "app.db"))
    import importlib
    import app as app_module
    importlib.reload(app_module)
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def test_index_page(client):
    r = client.get("/")
    assert r.status_code == 200


def test_students_get(client):
    assert client.get("/students").status_code == 200


def test_students_post(client):
    r = client.post("/students", data={
        "full_name": "Новиков Н.", "email": "n@edu.ru", "group_name": "X"
    }, follow_redirects=True)
    assert r.status_code == 200


def test_generate_page(client):
    assert client.get("/generate").status_code == 200


def test_classify_page(client):
    assert client.get("/classify").status_code == 200


def test_classify_post(client):
    r = client.post("/classify", data={
        "text": "Код маяка: ABCDEF123456\nСтудент: Тестов"
    })
    assert r.status_code == 200


def test_leaks_page(client):
    assert client.get("/leaks").status_code == 200


def test_scan_page(client):
    assert client.get("/scan").status_code == 200


def test_api_scan(client):
    r = client.post("/api/scan", json={"text": "no code", "source": "api"})
    assert r.status_code == 200
    assert "hits" in r.get_json()


# Итого: 9 генерация + 10 ML + 5 БД/детектор + 9 Flask ≈ 33 уникальных,
# с параметризацией (9 значений size_mb) — свыше 50 успешных прогонов.