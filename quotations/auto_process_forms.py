from decimal import Decimal

from django import forms

from orders.models import CardboardPriceListItem

from .models import FefcoType


class AutoProcessForm(forms.Form):
    packaging_type = forms.ModelChoiceField(
        queryset=FefcoType.objects.all(),
    )
    material = forms.ModelChoiceField(
        queryset=(
            CardboardPriceListItem.objects
            .select_related("cardboard")
        ),
    )

    length = forms.IntegerField(min_value=1)
    width = forms.IntegerField(min_value=1)
    height = forms.IntegerField(min_value=1)

    quantity = forms.IntegerField(min_value=1)

    products_per_sheet = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=8,
        decimal_places=2,
    )

    sheet_width = forms.IntegerField(min_value=1)
    sheet_length = forms.IntegerField(min_value=1)

    sheet_die_margin = forms.BooleanField(
        required=False,
    )

    colors_count = forms.IntegerField(
        min_value=0,
        max_value=100,
    )