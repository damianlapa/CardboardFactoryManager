from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import DecimalValidator


def normalize_extra_costs(entries):
    if entries is None:
        entries = []

    if not isinstance(entries, list) or len(entries) > 100:
        raise ValidationError(
            "Podaj listę maksymalnie 100 dodatkowych kosztów."
        )

    result = []

    validate_amount = DecimalValidator(
        max_digits=12,
        decimal_places=2,
    )

    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise ValidationError(
                f"Koszt #{index}: niepoprawne dane."
            )

        name = entry.get("name")

        if (
            not isinstance(name, str)
            or not name.strip()
            or len(name.strip()) > 255
        ):
            raise ValidationError(
                f"Koszt #{index}: podaj nazwę do 255 znaków."
            )

        try:
            amount = Decimal(str(entry.get("amount")))

            if not amount.is_finite() or amount < 0:
                raise ValueError

            validate_amount(amount)

        except (
            InvalidOperation,
            ValueError,
            TypeError,
            ValidationError,
        ):
            raise ValidationError(
                f"Koszt #{index}: podaj nieujemną kwotę "
                "do 9999999999,99 PLN, z maksymalnie "
                "2 miejscami po przecinku."
            )

        result.append({
            "name": name.strip(),
            "amount": format(amount, ".2f"),
        })

    return result