from decimal import Decimal, ROUND_CEILING

from django.core.exceptions import ValidationError

from ..models import QuotationProcessProfile


def rotation_pass_count(colors_count):
    if (
        isinstance(colors_count, bool)
        or not isinstance(colors_count, int)
        or colors_count < 0
    ):
        raise ValidationError(
            "Niepoprawna liczba kolorów."
        )

    return max(1, (colors_count + 1) // 2)


def calculate_process_time(
    *,
    process_code,
    sheet_quantity,
    product_quantity,
    sheet_width,
    sheet_length,
    flute,
    colors_count=0,
):
    profile = (
        QuotationProcessProfile.objects
        .select_related("work_station")
        .filter(code=process_code)
        .first()
    )

    if not profile or not profile.work_station_id:
        raise ValidationError(
            "Uzupełnij profil procesu i przypisz "
            "stanowisko produkcyjne."
        )

    rule = profile.flute_rules.filter(
        flute=flute.strip().upper(),
    ).first()

    if not rule:
        raise ValidationError(
            "Brak wydajności dla wybranej fali."
        )

    try:
        sheets, products, width, length = (
            Decimal(str(value))
            for value in (
                sheet_quantity,
                product_quantity,
                sheet_width,
                sheet_length,
            )
        )

        if any(
            not value.is_finite()
            or value <= 0
            or value != value.to_integral_value()
            for value in (sheets, products, width, length)
        ):
            raise ValueError

    except (ValueError, ArithmeticError):
        raise ValidationError(
            "Ilości i wymiary muszą być dodatnimi "
            "liczbami całkowitymi."
        )

    quantity = (
        sheets
        if profile.quantity_basis == "SHEETS"
        else products
    )

    passes = 1

    if process_code == "ROTATION_PRINT":
        if (
            colors_count < 1
            or profile.setup_per_color_minutes is None
        ):
            raise ValidationError(
                "Uzupełnij kolory oraz czas "
                "przygotowania na kolor."
            )

        passes = rotation_pass_count(colors_count)

    elif process_code == "ROTATION_NO_PRINT" and colors_count:
        raise ValidationError(
            "Dla nadruku wybierz profil rotacji z nadrukiem."
        )

    batch = Decimal(profile.first_batch_quantity)

    if quantity < batch:
        raise ValidationError(
            "Nakład jest mniejszy od skonfigurowanej "
            "pierwszej partii."
        )

    area = width * length / Decimal("1000000")

    if area <= profile.full_speed_area:
        speed = rule.max_speed

    elif area >= profile.min_speed_area:
        speed = rule.min_speed

    else:
        speed = (
            rule.max_speed
            - (
                rule.max_speed - rule.min_speed
            )
            * (
                area - profile.full_speed_area
            )
            / (
                profile.min_speed_area
                - profile.full_speed_area
            )
        )

    setup_count = (
        passes if profile.setup_per_pass else 1
    )

    batch_count = (
        passes if profile.first_batch_per_pass else 1
    )

    setup_minutes = (
        profile.setup_minutes * setup_count
    )

    if process_code == "ROTATION_PRINT":
        setup_minutes += (
            profile.setup_per_color_minutes
            * colors_count
        )

    startup_minutes = (
        rule.first_batch_minutes * batch_count
        if batch
        else Decimal("0")
    )

    remaining = (
        quantity * passes
        - batch * batch_count
    )

    run_minutes = (
        startup_minutes
        + remaining / speed * Decimal("60")
    )

    total_minutes = setup_minutes + run_minutes

    person_hours = (
        setup_minutes * profile.setup_workers
        + run_minutes * profile.run_workers
    ) / Decimal("60")

    def make_entry(minutes, workers):
        hours = (
            minutes / Decimal("60")
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_CEILING,
        )

        return {
            "work_station": profile.work_station_id,
            "employees": workers,
            "hours": str(hours),
        }

    if profile.setup_workers == profile.run_workers:
        entries = [
            make_entry(
                total_minutes,
                profile.run_workers,
            ),
        ]

    else:
        entries = []

        if setup_minutes:
            entries.append(
                make_entry(
                    setup_minutes,
                    profile.setup_workers,
                )
            )

        if run_minutes:
            entries.append(
                make_entry(
                    run_minutes,
                    profile.run_workers,
                )
            )

    return {
        "area_m2": area,
        "speed": speed,
        "passes": passes,
        "setup_minutes": setup_minutes,
        "run_minutes": run_minutes,
        "total_minutes": total_minutes,
        "machine_hours": total_minutes / Decimal("60"),
        "person_hours": person_hours,
        "setup_workers": profile.setup_workers,
        "run_workers": profile.run_workers,
        "work_entries": entries,
    }