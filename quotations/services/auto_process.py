from decimal import Decimal

from django.core.exceptions import ValidationError

from ..auto_process_forms import AutoProcessForm
from ..process_forms import PROCESS_CHOICES

from .process_time import calculate_process_time
from .sheet import calculate_sheet
from .pricing import sum_labor_hours

LABELS = dict(PROCESS_CHOICES)


def plan_quotation_process(params):
    form = AutoProcessForm(params)

    if not form.is_valid():
        raise ValidationError(
            "Uzupełnij FEFCO, materiał, ilość, użytki "
            "oraz dodatnie wymiary pudełka i arkusza."
        )

    data = form.cleaned_data

    code = data["packaging_type"].code.strip().zfill(4)

    if code not in ("0201", "0421", "0426", "0427", "0471"):
        raise ValidationError(
            "Automatyczny dobór procesu jest obecnie "
            "dostępny dla FEFCO 0201, 0421, 0426, 0427, 0471."
        )

    length = data["length"]
    width = data["width"]
    height = data["height"]

    sheet_s = data["sheet_width"]
    sheet_d = data["sheet_length"]
    uses = data["products_per_sheet"]

    if min(sheet_s, sheet_d) <= 0:
        raise ValidationError(
            "Niepoprawny format arkusza."
        )

    if code == "0201":

        # Najpierw wracamy do formatu bazowego.
        if data["sheet_die_margin"]:
            sheet_s -= 20
            sheet_d -= 20



        if uses < 1 and uses != Decimal("0.5"):
            raise ValidationError(
                "Obsługujemy 0,5 produktu z arkusza "
                "albo całkowitą liczbę użytków."
            )

        if uses >= 1 and uses != uses.to_integral_value():
            raise ValidationError(
                "Liczba użytków musi być całkowita "
                "albo wynosić 0,5."
            )

        # Wymuszenie połówek dla dużego opakowania.
        if length + width > 1250 and uses != Decimal("0.5"):
            half = calculate_sheet({
                "packaging_type": data["packaging_type"].pk,
                "material": data["material"].pk,
                "length": length,
                "width": width,
                "height": height,
                "products_per_sheet": "0.5",
            })

            if not half["ok"]:
                raise ValidationError(half["message"])

            sheet_s = half["sheet_width"]
            sheet_d = half["sheet_length"]
            uses = Decimal("0.5")

        halves = uses == Decimal("0.5")

        rotation_allowed = (
            sheet_s < 2550
            and 400 <= sheet_d <= 1600
            and length >= 160
            and width >= 160
            and 110 <= height <= 1050
            and (
                length + width <= 1250
                or halves
            )
        )

        slotter_allowed = (
            sheet_s <= 2460
            and 306 <= sheet_d <= 1500
            and length >= 220
            and width >= 120
            and 50 <= height <= 1050
        )

        working_s = sheet_s
        working_d = sheet_d
        die_margin = False

        if data["colors_count"]:
            if not rotation_allowed:
                raise ValidationError(
                    "Nadruk wymaga rotacji, ale pozycja "
                    "nie spełnia jej ograniczeń formatu "
                    "lub wymiarów pudełka."
                )

            processes = ["ROTATION_PRINT"]

        elif rotation_allowed:
            processes = ["ROTATION_NO_PRINT"]

        elif slotter_allowed:
            processes = ["SLOTTER"]

        else:
            working_s += 20
            working_d += 20
            die_margin = True

            def fits(max_s, max_d):
                return (
                    (
                        working_s <= max_s
                        and working_d <= max_d
                    )
                    or (
                        working_s <= max_d
                        and working_d <= max_s
                    )
                )

            if fits(1100, 700):
                processes = ["DIECUT_SMALL", "STRIPPING"]

            elif fits(1480, 1130):
                processes = ["DIECUT_LARGE", "STRIPPING"]

            else:
                raise ValidationError(
                    "Arkusz nie mieści się na żadnej "
                    "z obsługiwanych maszyn."
                )

        if halves:
            processes.append("GLUING_MANUAL")

        elif length + width > 400:
            processes.append("GLUER_AUTO")

        else:
            processes.append("GLUER_SEMI_AUTO")

        quotient, remainder = divmod(
            Decimal(data["quantity"]),
            uses,
        )

        sheets = int(quotient) + int(remainder != 0)

        entries = []
        stages = []
        errors = []
        person_hours = Decimal("0")

        for process_code in processes:
            try:
                result = calculate_process_time(
                    process_code=process_code,
                    sheet_quantity=sheets,
                    product_quantity=data["quantity"],
                    sheet_width=working_s,
                    sheet_length=working_d,
                    flute=data["material"].cardboard.flute,
                    colors_count=data["colors_count"],
                )

            except ValidationError as exc:
                errors.extend(
                    f"{LABELS[process_code]}: {message}"
                    for message in exc.messages
                )
                continue

            entries.extend(result["work_entries"])
            person_hours += result["person_hours"]

            stages.append({
                "code": process_code,
                "name": LABELS[process_code],
                "minutes": str(result["total_minutes"]),
                "passes": result["passes"],
            })

        if errors:
            raise ValidationError(errors)

        hours = sum_labor_hours(entries)

        return {
            "work_entries": entries,
            "hours": str(hours),
            "person_hours": str(person_hours),
            "stages": stages,
            "sheet_quantity": sheets,
            "products_per_sheet": str(uses),
            "sheet_width": working_s,
            "sheet_length": working_d,
            "sheet_die_margin": die_margin,
            "message": (
                " → ".join(
                    LABELS[process_code]
                    for process_code in processes
                )
                + f" · arkusz roboczy {working_s} × {working_d} mm"
            ),
        }

    elif code in ("0421", "0426", "0427", "0471"):
        processes = []

        rotation_allowed = (
                sheet_s < 2550 and
                sheet_d <= 1600
        )

        working_s = sheet_s
        working_d = sheet_d

        if data["colors_count"]:
            if not rotation_allowed:
                raise ValidationError(
                    "Nadruk wymaga rotacji, ale pozycja "
                    "nie spełnia jej ograniczeń formatu "
                    "lub wymiarów pudełka."
                )

            processes += ["ROTATION_PRINT"]

        working_s += 20
        working_d += 20
        die_margin = True

        def fits(max_s, max_d):
            return (
                    (
                            working_s <= max_s
                            and working_d <= max_d
                    )
                    or (
                            working_s <= max_d
                            and working_d <= max_s
                    )
            )

        if fits(1100, 700):
            processes += ["DIECUT_SMALL", "STRIPPING"]

        elif fits(1480, 1130):
            processes += ["DIECUT_LARGE", "STRIPPING"]

        elif fits(2400, 1600):
            processes += ["DIECUT_ROTATION"]
            working_s += 10
            working_d += 10

        else:
            raise ValidationError(
                "Arkusz nie mieści się na żadnej "
                "z obsługiwanych maszyn."
            )

        quotient, remainder = divmod(
            Decimal(data["quantity"]),
            uses,
        )

        sheets = int(quotient) + int(remainder != 0)

        entries = []
        stages = []
        errors = []
        person_hours = Decimal("0")

        for process_code in processes:
            try:
                result = calculate_process_time(
                    process_code=process_code,
                    sheet_quantity=sheets,
                    product_quantity=data["quantity"],
                    sheet_width=working_s,
                    sheet_length=working_d,
                    flute=data["material"].cardboard.flute,
                    colors_count=data["colors_count"],
                )

            except ValidationError as exc:
                errors.extend(
                    f"{LABELS[process_code]}: {message}"
                    for message in exc.messages
                )
                continue

            entries.extend(result["work_entries"])
            person_hours += result["person_hours"]

            stages.append({
                "code": process_code,
                "name": LABELS[process_code],
                "minutes": str(result["total_minutes"]),
                "passes": result["passes"],
            })

        if errors:
            raise ValidationError(errors)

        hours = sum_labor_hours(entries)

        return {
            "work_entries": entries,
            "hours": str(hours),
            "person_hours": str(person_hours),
            "stages": stages,
            "sheet_quantity": sheets,
            "products_per_sheet": str(uses),
            "sheet_width": working_s,
            "sheet_length": working_d,
            "sheet_die_margin": die_margin,
            "message": (
                    " → ".join(
                        LABELS[process_code]
                        for process_code in processes
                    )
                    + f" · arkusz roboczy {working_s} × {working_d} mm"
            ),
        }