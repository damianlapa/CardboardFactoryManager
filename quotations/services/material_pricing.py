from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Q, Value, DecimalField

from orders.models import (
    CardboardPriceListItem,
    CardboardPriceTier,
)

from .sheet_quantities import get_order_area


def available_materials(quotation_date):
    return (
        CardboardPriceListItem.objects
        .select_related(
            "cardboard",
            "price_list__provider",
        )
        .filter(
            price_list__valid_from__lte=quotation_date,
        )
        .filter(
            Q(price_list__valid_to__isnull=True)
            | Q(price_list__valid_to__gte=quotation_date)
        )
    )


def applicable_tiers(area):
    # Zachowujemy dokładną powierzchnię, bez zaokrąglania
    # jej do dwóch miejsc przed wyborem progu.
    area_value = Value(
        area,
        output_field=DecimalField(
            max_digits=38,
            decimal_places=6,
        ),
    )

    return (
        CardboardPriceTier.objects
        .filter(min_area_m2__lte=area_value)
        .filter(
            Q(max_area_m2__isnull=True)
            | Q(max_area_m2__gte=area_value)
        )
        .order_by("-min_area_m2", "pk")
    )


def resolve_material_rate(
    *,
    material,
    quotation_date,
    quantity,
    products_per_sheet,
    sheet_width,
    sheet_length,
    manual=False,
    manual_price=None,
):
    price_list = material.price_list

    if (
        price_list.valid_from > quotation_date
        or (
            price_list.valid_to is not None
            and price_list.valid_to < quotation_date
        )
    ):
        raise ValidationError(
            "Wybrany materiał pochodzi z cennika "
            "nieobowiązującego w dacie wyceny."
        )

    sheets, area = get_order_area(
        quantity,
        products_per_sheet,
        sheet_width,
        sheet_length,
    )

    if manual:
        if manual_price is None:
            raise ValidationError(
                "Podaj ręczną cenę za 1000 m² "
                "albo włącz Auto."
            )

        price = Decimal(str(manual_price))

        if not price.is_finite() or price < 0:
            raise ValidationError(
                "Niepoprawna ręczna cena materiału."
            )

        return {
            "price": price,
            "area_m2": area,
            "sheets": sheets,
            "tier_label": "Cena ręczna",
        }

    tier = (
        applicable_tiers(area)
        .filter(item=material)
        .first()
    )

    if tier is None:
        raise ValidationError(
            f"Brak progu cenowego dla {area:f} m². "
            "Wybierz inny materiał albo ustaw cenę ręcznie."
        )

    upper = (
        tier.max_area_m2
        if tier.max_area_m2 is not None
        else "∞"
    )

    return {
        "price": tier.price_per_1000_m2,
        "area_m2": area,
        "sheets": sheets,
        "tier_label": f"{tier.min_area_m2}–{upper} m²",
    }