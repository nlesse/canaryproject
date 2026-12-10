import os
import uuid
import hashlib
import random
import string
from datetime import datetime

MIN_SIZE_MB = 2
MAX_SIZE_MB = 200


def generate_canary_code() -> str:
    return uuid.uuid4().hex.upper()[:24]


def _human_marker_block(canary_code, student_name, email, material, size_kb=4):
    """
    Человекочитаемый блок-маяк, который будет вшит в файл.
    """
    lines = [
        "=" * 70,
        "  CANARY TRACE — КОНФИДЕНЦИАЛЬНЫЙ МАРКЕР",
        "=" * 70,
        f"  Код маяка      : {canary_code}",
        f"  Студент        : {student_name}",
        f"  E-mail         : {email}",
        f"  Материал       : {material}",
        f"  Сформирован    : {datetime.utcnow().isoformat()}",
        "  Назначение     : персональная копия. Любое распространение",
        "                   отслеживается по данному коду.",
        "=" * 70,
    ]
    block = "\n".join(lines) + "\n"
    target = size_kb * 1024
    if len(block) < target:
        block += ("#" * 60 + "\n") * ((target - len(block)) // 61 + 1)
    return block


def _random_filler(chunk_size=1024 * 1024):
    """Случайный текстовый шум для достижения нужного объёма."""
    words = ["lorem", "ipsum", "dolor", "sit", "amet", "consectetur",
             "adipiscing", "elit", "sed", "do", "eiusmod", "tempor"]
    while True:
        buf = []
        size = 0
        while size < chunk_size:
            line = " ".join(random.choices(words, k=12)) + ".\n"
            buf.append(line)
            size += len(line)
        yield "".join(buf)


def generate_canary_file(out_dir, student, material_name,
                         target_size_mb=5):
    """
    Генерирует canary-файл заданного размера (2..200 МБ).
    Возвращает dict с путём, кодом, размером, sha256.
    """
    if not (MIN_SIZE_MB <= target_size_mb <= MAX_SIZE_MB):
        raise ValueError(f"Размер должен быть в диапазоне "
                         f"{MIN_SIZE_MB}–{MAX_SIZE_MB} МБ")

    os.makedirs(out_dir, exist_ok=True)
    code = generate_canary_code()
    safe_material = "".join(c for c in material_name if c.isalnum() or c in " _-")[:40]
    filename = f"{student['id']}_{safe_material.replace(' ','_')}_{code[:8]}.txt"
    path = os.path.join(out_dir, filename)

    header = _human_marker_block(
        code, student["full_name"], student["email"], material_name
    )
    target_bytes = target_size_mb * 1024 * 1024

    sha = hashlib.sha256()
    written = 0
    with open(path, "w", encoding="utf-8") as f:
        f.write(header)
        written += len(header.encode("utf-8"))
        sha.update(header.encode("utf-8"))

        # Каждые ~2 МБ вшиваем дополнительный маяк (скрытые маркеры)
        chunk_iter = _random_filler()
        next_marker_at = 2 * 1024 * 1024
        while written < target_bytes:
            chunk = next(chunk_iter)
            if written >= next_marker_at:
                hidden = f"\n\n[#CANARY:{code}|{student['email']}|{material_name}]\n\n"
                f.write(hidden)
                written += len(hidden.encode("utf-8"))
                sha.update(hidden.encode("utf-8"))
                next_marker_at += 2 * 1024 * 1024
            f.write(chunk)
            written += len(chunk.encode("utf-8"))
            sha.update(chunk.encode("utf-8"))

        # Финальный маяк
        footer = f"\n\n{_human_marker_block(code, student['full_name'], student['email'], material_name, size_kb=2)}"
        f.write(footer)
        written += len(footer.encode("utf-8"))
        sha.update(footer.encode("utf-8"))

    return {
        "path": path,
        "filename": filename,
        "canary_code": code,
        "size_bytes": written,
        "size_mb": round(written / (1024 * 1024), 2),
        "sha256": sha.hexdigest(),
    }