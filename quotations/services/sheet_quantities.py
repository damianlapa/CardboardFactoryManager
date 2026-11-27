from decimal import Decimal, localcontext

from django.core.exceptions import ValidationError


def get_order_area(
    quantity,
    products_per_sheet,
    sheet_width,
    sheet_length,
):
    try:
        quantity, uses, width, length = (
            Decimal(str(value))
            for value in (
                quantity,
                products_per_sheet,
                sheet_width,
                sheet_length,
            )
        )

        if any(
            not value.is_finite() or value <= 0
            for value in (quantity, uses, width, length)
        ):
            raise ValueError

        if any(
            value != value.to_integral_value()
            for value in (quantity, width, length)
        ):
            raise ValueError

        with localcontext() as context:
            context.prec = 50

            whole, remainder = divmod(quantity, uses)

            sheets = (
                int(whole)
                + int(remainder != 0)
            )

            area = (
                width * length * Decimal(sheets)
                / Decimal("1000000")
            )

            return sheets, area

    except (ValueError, ArithmeticError):
        raise ValidationError(
            "Uzupełnij ilość, użytki i wymiary arkusza."
        )