"""Валидация полей до начала транзакции."""

from .cards import WEIGHTS, relations
from .matching import validate_weights


def parse_weights(values):
    if any(not v.isascii() or not v.isdecimal() or len(v) > 3 for v in values.values()):
        raise ValueError("Для каждого из пяти весов укажите целое число от 0 до 100.")
    weights = {key: int(v) for key, v in values.items()}
    validate_weights(weights)
    return weights


def validate(form, kind, refs, editing):
    errors = []
    data = {}
    project = kind == "project"
    name = "title" if project else "name"
    funding = "needs_funding" if project else "provides_funding"

    for field, label, size in [(name, "Название", 160), ("description", "Описание", 5000)]:
        text = form.get(field, "").strip()
        data[field] = text
        if not text or len(text) > size or "\x00" in text:
            errors.append(f"{label} должно содержать от 1 до {size} символов.")

    data[funding] = form.get(funding, "0")
    if data[funding] not in ("0", "1"):
        errors.append("Укажите, требуется ли финансирование или доступно ли оно.")

    if project:
        for field, key, label in [
            ("genre_id", "genres", "жанр"),
            ("platform_id", "platforms", "платформу"),
            ("stage_id", "stages", "стадию разработки"),
            ("preferred_format_id", "formats", "формат сотрудничества"),
        ]:
            data[field] = form.get(field, "")
            if data[field] not in refs[key]:
                errors.append(f"Выберите {label} из списка.")

        if editing and any("weight_" + key in form for key in WEIGHTS):
            values = {key: form.get("weight_" + key, "") for key in WEIGHTS}
            data.update({"weight_" + key: value for key, value in values.items()})
            try:
                parse_weights(values)
            except ValueError as exc:
                errors.append(str(exc))

    labels = {"genres": "Жанры", "platforms": "Платформы", "services": "Услуги",
              "stages": "Стадии разработки", "formats": "Форматы сотрудничества"}
    for key in relations(kind):
        selected = form.getlist(key)
        data[key] = selected
        if len(set(selected)) != len(selected) or any(v not in refs[key] for v in selected):
            errors.append(f"Проверьте выбранные значения в разделе «{labels[key]}».")
        elif key != "services" and not selected:
            errors.append(f"Выберите хотя бы один вариант в разделе «{labels[key]}».")

    if not project:
        for genre, label in refs["genres"].items():
            field = "games_" + genre
            value = form.get(field, "")
            data[field] = value
            if genre in data["genres"] and (
                not value.isascii() or not value.isdecimal() or len(value) > 19
                or int(value) > 2**63 - 1
            ):
                errors.append(f"«{label}» — укажите целое неотрицательное число игр.")
    return data, errors
