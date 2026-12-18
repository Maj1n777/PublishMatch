"""Взвешенная оценка без зависимостей от Flask и SQLite."""

from fractions import Fraction


CRITERIA = ("genre", "marketing", "cooperation", "funding", "experience")


def validate_weights(weights):
    """Проверить пять целочисленных весов в процентах."""
    if set(weights) != set(CRITERIA) or any(
        type(w) is not int or not 0 <= w <= 100 for w in weights.values()
    ):
        raise ValueError("Для каждого из пяти весов укажите целое число от 0 до 100.")
    if sum(weights.values()) != 100:
        raise ValueError("Сумма весов должна быть равна 100%.")


def contributions(scores, weights):
    """Вклад критериев в процентных пунктах. Неизвестный вклад сохраняется."""
    validate_weights(weights)
    parts = {}
    for key in CRITERIA:
        score = scores.get(key)
        if score is not None and not 0 <= score <= 100:
            raise ValueError("Оценка должна быть в диапазоне от 0 до 100.")
        parts[key] = None if score is None else Fraction(weights[key] * score, 100)
    return parts


def total_score(parts, weights):
    if any(value is None and weights[key] for key, value in parts.items()):
        return None
    return sum(value for value in parts.values() if value is not None)


def weighted_score(scores, weights):
    """Вернуть точную оценку или None, если для расчёта не хватает данных."""
    return total_score(contributions(scores, weights), weights)


def check_eligibility(project, publisher):
    """Различать подтверждённое несовпадение и неизвестные условия приёма."""
    rejected, missing = [], []
    for key, target in (("platforms", "platform_id"), ("stages", "stage_id")):
        options = publisher.get(key)
        if options is None:
            missing.append(key)
        elif project[target] not in options:
            rejected.append(key)
    return rejected, missing


def support_score(options, target):
    if options is None:
        return None
    return 100 if target in options else 0


def service_score(required, offered):
    if not required:
        return 100
    if offered is None:
        return None
    return Fraction(100 * len(required & offered), len(required))


def experience_score(games):
    if games is None:
        return None
    if type(games) is not int or games < 0:
        raise ValueError("Укажите целое неотрицательное число изданных игр.")
    return 0 if games == 0 else 50 if games == 1 else 100


def criterion_scores(project, publisher):
    genre = project["genre_id"]
    games = (publisher.get("experience") or {}).get(genre)
    funding = publisher.get("provides_funding")
    if not project["needs_funding"]:
        funding = True
    return {
        "genre": support_score(publisher.get("genres"), genre),
        "marketing": service_score(project["services"], publisher.get("services")),
        "cooperation": support_score(publisher.get("formats"), project["preferred_format_id"]),
        "funding": None if funding is None else (100 if funding else 0),
        "experience": experience_score(games),
    }


def match_publishers(project, publishers, weights):
    """Разделить каталог на рейтинг, неполные карточки и исключения."""
    validate_weights(weights)
    ranked, incomplete, excluded = [], [], []
    for publisher in publishers:
        rejected, missing = check_eligibility(project, publisher)
        row = {"publisher": publisher, "rejected": rejected, "missing": missing,
               "scores": None, "total": None}
        if rejected:
            excluded.append(row)
        elif missing:
            incomplete.append(row)
        else:
            scores = criterion_scores(project, publisher)
            row["scores"] = scores
            row["missing"] = [key for key, value in scores.items() if value is None]
            row["parts"] = contributions(scores, weights)
            row["total"] = total_score(row["parts"], weights)
            row["matched_services"] = project["services"] & publisher["services"] if (
                project["services"] and scores["marketing"] is not None
            ) else None
            if row["total"] is None:
                incomplete.append(row)
            else:
                ranked.append(row)

    ranked.sort(key=lambda row: (-row["total"], row["publisher"]["id"]))
    return {"ranked": ranked, "incomplete": incomplete, "excluded": excluded}
