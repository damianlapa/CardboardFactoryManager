from decimal import Decimal, ROUND_HALF_UP, localcontext

from django.core.exceptions import ValidationError

from .extra_costs import normalize_extra_costs


INK_PRICE_PER_KG = Decimal("10.00")
INK_WASTE_KG = Decimal("1.00")


def sum_labor_hours(entries):
    return sum(
        (
            Decimal(str(entry["hours"]))
            * Decimal(str(entry["employees"]))
            for entry in entries
        ),
        Decimal("0.00"),
    )


def calculate_item_price(
    *,
    quantity,
    products_per_sheet,
    sheet_width,
    sheet_length,
    material_price,
    labor_hours,
    labor_hour_cost,
    print_colors,
    extra_costs=None,
):
    extra_costs = normalize_extra_costs(extra_costs)
    if labor_hour_cost is None:
        raise ValidationError(
            "Uzupełnij koszt roboczogodziny wyceny."
        )

    try:
        q, uses, width, length, material, hours, rate = (
            Decimal(str(value))
            for value in (
                quantity,
                products_per_sheet,
                sheet_width,
                sheet_length,
                material_price,
                labor_hours,
                labor_hour_cost,
            )
        )

        values = (
            q, uses, width, length, material, hours, rate,
        )

        if any(not value.is_finite() for value in values):
            raise ValueError

        if min(q, uses, width, length) <= 0:
            raise ValueError

        if min(material, hours, rate) < 0:
            raise ValueError

        if any(
            value != value.to_integral_value()
            or value > 2147483647
            for value in (q, width, length)
        ):
            raise ValueError

        if not isinstance(print_colors, list):
            raise ValueError

        consumptions = [
            Decimal(str(color["consumption_per_1000"]))
            for color in print_colors
        ]

        if any(
            not value.is_finite() or value < 0
            for value in consumptions
        ):
            raise ValueError

        consumption = sum(
            consumptions,
            Decimal("0"),
        )

    except (ValueError, ArithmeticError, KeyError, TypeError):
        raise ValidationError(
            "Niepoprawne dane do obliczenia ceny."
        )

    with localcontext() as context:
        context.prec = 50

        quotient, remainder = divmod(q, uses)

        sheets = (
            int(quotient)
            + int(remainder != 0)
        )

        # Wymiary w mm, cena materiału w PLN/1000 m².
        sheet_price = (
            width * length * material
            / Decimal("1000000000")
        )

        material_total = sheet_price * sheets

        # hours oznacza już łączne roboczogodziny.
        labor_total = hours * rate

        if print_colors:
            ink_kg = (
                INK_WASTE_KG
                + consumption * q / Decimal("1000")
            )
        else:
            ink_kg = Decimal("0")

        ink_total = ink_kg * INK_PRICE_PER_KG

        extra_total = sum(
            (
                Decimal(entry["amount"])
                for entry in extra_costs
            ),
            Decimal("0.00"),
        )

        total = (
                material_total
                + labor_total
                + ink_total
                + extra_total
        )

        unit_price = (total / q).quantize(
            Decimal("0.0001"),
            rounding=ROUND_HALF_UP,
        )

        if unit_price > Decimal("9999999999.9999"):
            raise ValidationError(
                "Obliczona cena przekracza zakres pola ceny."
            )

        def format_value(value, precision):
            return str(
                value.quantize(
                    Decimal(precision),
                    rounding=ROUND_HALF_UP,
                )
            )

        return {
            "unit_price": str(unit_price),
            "sheet_price": format_value(
                sheet_price, "0.0001"
            ),
            "sheet_quantity": sheets,
            "material_total": format_value(
                material_total, "0.01"
            ),
            "labor_total": format_value(
                labor_total, "0.01"
            ),
            "ink_kg": format_value(
                ink_kg, "0.0001"
            ),
            "ink_total": format_value(
                ink_total, "0.01"
            ),
            "total_cost": format_value(
                total, "0.01"
            ),
            "extra_total": format_value(
                extra_total, "0.01"
            ),
        }