from django.core.paginator import Paginator
from django.db.models import F, Min, Q
from django.db.models.functions import Trim, Upper

from orders.models import CardboardPriceListItem
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import (
    F,
    OuterRef,
    Q,
    Subquery,
    Value,
    DecimalField,
)
from django.db.models.functions import Trim, Upper

from .material_pricing import (
    available_materials,
    applicable_tiers,
)
from .sheet_quantities import get_order_area


def material_label(item):
    cardboard = item.cardboard
    price_list = item.price_list

    return (
        f"{cardboard.index} | "
        f"{cardboard.layers}{cardboard.flute} | "
        f"{cardboard.gsm} g/m² | "
        f"{price_list.provider} | "
        f"cennik {price_list.number or price_list.pk}"
    )


def search_materials(params, *, quotation_date):
    search = params.get("search", "").strip()[:200]
    flute = params.get("flute", "").strip().upper()
    gsm = params.get("gsm", "").strip()

    empty = {
        "rows": [],
        "page": 1,
        "pages": 1,
        "count": 0,
    }

    if flute not in {"", "B", "C", "E", "EB", "BC"}:
        return {**empty, "error": "Niepoprawna fala."}

    if gsm:
        try:
            gsm = int(gsm)

            if not 1 <= gsm <= 2147483647:
                raise ValueError

        except ValueError:
            return {
                **empty,
                "error": "Podaj poprawną gramaturę.",
            }

    queryset = available_materials(quotation_date)

    if search:
        queryset = queryset.filter(
            Q(cardboard__index__icontains=search)
            | Q(price_list__provider__name__icontains=search)
            | Q(price_list__number__icontains=search)
        )

    if flute:
        queryset = queryset.annotate(
            flute_key=Upper(Trim("cardboard__flute")),
        ).filter(
            flute_key=flute,
        )

    if gsm:
        queryset = queryset.filter(
            cardboard__gsm__gte=gsm,
        )

    try:
        _, area = get_order_area(
            *(
                params.get(name, "")
                for name in (
                    "quantity",
                    "products_per_sheet",
                    "sheet_width",
                    "sheet_length",
                )
            )
        )

    except ValidationError:
        area = None

    if area is not None:
        tiers = applicable_tiers(area).filter(
            item_id=OuterRef("pk"),
        )

        queryset = queryset.annotate(
            selected_price=Subquery(
                tiers.values("price_per_1000_m2")[:1]
            ),
            selected_min=Subquery(
                tiers.values("min_area_m2")[:1]
            ),
            selected_max=Subquery(
                tiers.values("max_area_m2")[:1]
            ),
        )

    else:
        number = DecimalField(
            max_digits=12,
            decimal_places=2,
        )

        queryset = queryset.annotate(
            selected_price=Value(None, output_field=number),
            selected_min=Value(None, output_field=number),
            selected_max=Value(None, output_field=number),
        )

    queryset = queryset.order_by(
        F("selected_price").asc(nulls_last=True),
        "-price_list__valid_from",
        "cardboard__index",
        "pk",
    )

    page = Paginator(queryset, 30).get_page(
        params.get("page")
    )

    rows = []

    for item in page:
        upper = (
            item.selected_max
            if item.selected_max is not None
            else "∞"
        )

        rows.append({
            "id": item.pk,
            "index": item.cardboard.index,
            "label": material_label(item),
            "gsm": item.cardboard.gsm,
            "flute": item.cardboard.flute,
            "date_start": (
                item.price_list.valid_from.isoformat()
            ),
            "date_end": (
                item.price_list.valid_to.isoformat()
                if item.price_list.valid_to
                else ""
            ),
            "price_per_1000_m2": (
                str(item.selected_price)
                if item.selected_price is not None
                else None
            ),
            "price_range": (
                f"{item.selected_min}–{upper} m²"
                if item.selected_price is not None
                else ""
            ),
        })

    return {
        "rows": rows,
        "page": page.number,
        "pages": page.paginator.num_pages,
        "count": page.paginator.count,
        "area_m2": str(area) if area is not None else None,
    }