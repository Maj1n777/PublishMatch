"""Вымышленные компании, проекты и показатели для учебной демонстрации."""


def seed_demo(db):
    result = db.execute(
        "INSERT INTO seed_history (name) VALUES ('demo-v1') ON CONFLICT DO NOTHING"
    )
    if result.rowcount == 0:
        return

    def lookup(table, *names):
        # Имена таблиц заданы в коде, значения передаются параметрами.
        ids = []
        for name in names:
            db.execute(
                f"INSERT INTO {table} (name) VALUES (?) ON CONFLICT(name) DO NOTHING",
                (name,),
            )
            row = db.execute(f"SELECT id FROM {table} WHERE name = ?", (name,)).fetchone()
            ids.append(row[0])
        return ids

    adventure, puzzle, strategy, rpg, action, sim = lookup(
        "genres", "Приключение", "Головоломка", "Стратегия", "Ролевая игра",
        "Экшен", "Симулятор",
    )
    pc, console, mobile = lookup("platforms", "ПК", "Консоли", "Мобильные устройства")
    prototype, alpha, beta, release = lookup(
        "development_stages", "Прототип", "Альфа", "Бета", "Готова к выпуску"
    )
    marketing, localization, qa, porting, pr = lookup(
        "services", "Маркетинг", "Локализация", "Тестирование", "Портирование",
        "Связи с прессой",
    )
    full, joint, service = lookup(
        "cooperation_formats", "Полное издание", "Совместное издание", "Отдельные услуги"
    )

    def publisher(name, description, funds, experience, platforms, stages, services, formats):
        publisher_id = db.execute(
            """INSERT INTO publishers (name, description, provides_funding, is_demo)
               VALUES (?, ?, ?, 1)""",
            (name, description, funds),
        ).lastrowid
        db.executemany(
            """INSERT INTO publisher_genres (publisher_id, genre_id, games_published)
               VALUES (?, ?, ?)""",
            [(publisher_id, genre, count) for genre, count in experience.items()],
        )
        for table, column, values in [
            ("publisher_platforms", "platform_id", platforms),
            ("publisher_stages", "stage_id", stages),
            ("publisher_services", "service_id", services),
            ("publisher_formats", "format_id", formats),
        ]:
            db.executemany(
                f"INSERT INTO {table} (publisher_id, {column}) VALUES (?, ?)",
                [(publisher_id, value) for value in values],
            )

    publisher(
        "Маяк Семи Морей", "Издаёт сюжетные приключения для ПК и консолей.", True,
        {adventure: 12, puzzle: 4}, [pc, console], [prototype, alpha],
        [marketing, localization, pr], [full, joint],
    )
    publisher(
        "Кубик Севера", "Помогает выпускать мобильные головоломки.", False,
        {puzzle: 18, sim: 2}, [mobile], [beta, release],
        [marketing, qa], [service],
    )
    publisher(
        "Лисья Орбита", "Поддерживает разработку стратегий и симуляторов.", True,
        {strategy: 9, sim: 7}, [pc], [prototype, alpha, beta],
        [marketing, qa, localization], [joint],
    )
    publisher(
        "Перо Грифона", "Специализируется на ролевых играх с большим объёмом текста.", True,
        {rpg: 15, adventure: 5}, [pc, console], [alpha, beta],
        [localization, qa, pr], [full],
    )
    publisher(
        "Медный Импульс", "Адаптирует динамичные игры для консолей.", False,
        {action: 11, rpg: 3}, [console], [beta, release],
        [porting, qa, pr], [joint, service],
    )
    publisher(
        "Соты Луны", "Продвигает небольшие игры на нескольких платформах.", False,
        {sim: 6, puzzle: 8, adventure: 3}, [pc, mobile], [alpha, beta, release],
        [marketing, porting, localization, qa], [service, joint],
    )

    def project(title, description, genre, platform, stage, funds, preferred, services):
        project_id = db.execute(
            """INSERT INTO projects
               (title, description, genre_id, platform_id, stage_id, needs_funding,
                preferred_format_id, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
            (title, description, genre, platform, stage, funds, preferred),
        ).lastrowid
        db.execute("INSERT INTO project_weights (project_id) VALUES (?)", (project_id,))
        db.executemany(
            "INSERT INTO project_services (project_id, service_id) VALUES (?, ?)",
            [(project_id, value) for value in services],
        )

    project(
        "Почта туманных островов", "Курьер восстанавливает связь между островами.",
        adventure, pc, prototype, True, full, [marketing, localization],
    )
    project(
        "Сад из шестерёнок", "Игрок собирает механизмы для полива необычного сада.",
        puzzle, mobile, beta, False, service, [qa, marketing],
    )


# В таблице offers нет поля is_demo. Метка остаётся с примером при редактировании.
DEMO_OFFER_PREFIX = "[Демо · вымышленное предложение]\n"


def seed_offers(db):
    """Однократно добавить предложения только к исходным вымышленным карточкам."""
    if db.execute("SELECT 1 FROM seed_history WHERE name = 'offers-v1'").fetchone():
        return
    project = db.execute(
        "SELECT id FROM projects WHERE is_demo = 1 AND title = ? ORDER BY id LIMIT 1",
        ("Почта туманных островов",),
    ).fetchone()
    if project is None:
        return

    examples = [
        ("Лисья Орбита", 2500000, "USD", 75, "Права на игру остаются у студии.",
         "Участие в двух онлайн-фестивалях и рассылка ключей авторам обзоров.",
         18, ""),
        ("Перо Грифона", 180000000, "RUB", 70,
         "Права остаются у разработчика. Издатель получает исключительную лицензию на ПК.",
         "Локализация на три языка, работа с прессой и подготовка страницы игры.",
         24, "Возврат аванса из выручки до распределения дохода."),
        ("Маяк Семи Морей", 240000000, "RUB", 65,
         "Студия сохраняет права на игру и продолжения.",
         "Два трейлера, рекламная кампания и продвижение в течение полугода после релиза.",
         36, "Выплата финансирования по этапам разработки."),
    ]
    for name, amount, code, share, ip, marketing, months, extra in examples:
        publisher = db.execute(
            "SELECT id FROM publishers WHERE is_demo = 1 AND name = ?", (name,)
        ).fetchone()
        if publisher is not None:
            db.execute("""
                INSERT INTO offers (project_id, publisher_id, funding_minor_units, currency,
                    developer_share_percent, ip_terms, marketing_commitments,
                    duration_months, additional_terms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (project[0], publisher[0], amount, code, share, ip, marketing, months,
                  DEMO_OFFER_PREFIX + extra))
    db.execute("INSERT INTO seed_history (name) VALUES ('offers-v1')")
