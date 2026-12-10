"""
ML-модуль: классифицирует фрагмент текста маяка в человекочитаемый формат.

Классы (метки):
  - "personal_copy"    — персональная копия (имя/почта/код)
  - "hidden_marker"    — скрытый технический маркер [#CANARY:...]
  - "header_footer"    — заголовок/подвал документа
  - "noise"            — случайный текст (не маяк)
"""

import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

LABELS = ["personal_copy", "hidden_marker", "header_footer", "noise"]

_HUMAN_HINTS = [
    "код маяка", "студент", "e-mail", "материал", "персональная копия",
    "canary trace", "конфиденциальный маркер", "назначение"
]


def _make_training_data():
    samples = []
    labels = []

    # personal_copy
    for i in range(60):
        samples.append(
            f"Код маяка: ABC{i}XYZ\nСтудент: Иванов Иван\nE-mail: ivan{i}@mail.ru\n"
            f"Материал: Лекция {i}\nПерсональная копия."
        )
        labels.append("personal_copy")

    # hidden_marker
    for i in range(60):
        samples.append(f"[#CANARY:ABCDEF{i}123456|student{i}@mail.ru|Лекция_{i}]")
        labels.append("hidden_marker")

    # header_footer
    for i in range(60):
        samples.append(
            f"====== CANARY TRACE ======\nКод маяка : CODE{i}\n"
            f"Сформирован : 2026-01-01\n=========================="
        )
        labels.append("header_footer")

    # noise
    for i in range(60):
        samples.append(
            f"lorem ipsum dolor sit amet consectetur adipiscing elit sed do "
            f"eiusmod tempor incididunt ut labore et dolore magna aliqua {i}"
        )
        labels.append("noise")

    return samples, labels


def train_classifier():
    X, y = _make_training_data()
    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True,
                                   min_df=1, max_features=3000)),
        ("clf", LogisticRegression(max_iter=1000)),
    ])
    pipe.fit(X, y)
    return pipe


class BeaconClassifier:
    def __init__(self):
        self.model = train_classifier()

    def classify(self, text: str):
        if not text or not text.strip():
            return {
                "label": "noise",
                "label_ru": "Нет данных / шум",
                "confidence": 0.0,
                "extracted": {},
            }

        # Извлекаем поля до/после классификации
        extracted = extract_fields(text)
        pred = self.model.predict([text])[0]
        proba = self.model.predict_proba([text]).max()

        return {
            "label": pred,
            "label_ru": _ru_label(pred),
            "confidence": round(float(proba), 4),
            "extracted": extracted,
        }


def _ru_label(label):
    return {
        "personal_copy": "Персональная копия (маяк с данными студента)",
        "hidden_marker": "Скрытый технический маркер",
        "header_footer": "Заголовок/подвал документа",
        "noise": "Случайный текст (не маяк)",
    }[label]


def extract_fields(text: str):
    """Парсит человекочитаемые поля из текста маяка."""
    result = {}
    patterns = {
        "canary_code": r"Код маяка\s*[:|]?\s*([A-F0-9]{8,32})",
        "student": r"Студент\s*:\s*(.+)",
        "email": r"([\w.+-]+@[\w-]+\.[\w.-]+)",
        "material": r"Материал\s*:\s*(.+)",
        "hidden": r"\[#CANARY:([^\]]+)\]",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            result[key] = m.group(1).strip()
    return result


def humanize(text: str):
    """
    Приводит найденный маяк к человекочитаемому виду.
    """
    clf = BeaconClassifier()
    res = clf.classify(text)
    ex = res["extracted"]
    parts = [f"Тип маяка: {res['label_ru']} (уверенность {res['confidence']:.0%})."]
    if ex.get("canary_code"):
        parts.append(f"Код: {ex['canary_code']}")
    if ex.get("student"):
        parts.append(f"Студент: {ex['student']}")
    if ex.get("email"):
        parts.append(f"E-mail: {ex['email']}")
    if ex.get("material"):
        parts.append(f"Материал: {ex['material']}")
    if ex.get("hidden"):
        parts.append(f"Скрытый маркер: {ex['hidden']}")
    if len(parts) == 1:
        parts.append("Поля не распознаны — вероятно, это не маяк.")
    return res, " | ".join(parts)