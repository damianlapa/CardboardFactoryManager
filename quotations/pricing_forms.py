from decimal import Decimal

from django import forms

from .forms import PrintColorForm

from orders.models import CardboardPriceListItem

from .services.material_pricing import available_materials


class PriceCalculationForm(forms.Form):
    quantity = forms.IntegerField(
        min_value=1,
        max_value=2147483647,
    )
    products_per_sheet = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=8,
        decimal_places=2,
    )
    sheet_width = forms.IntegerField(
        min_value=1,
        max_value=2147483647,
    )
    sheet_length = forms.IntegerField(
        min_value=1,
        max_value=2147483647,
    )
    material_price = forms.DecimalField(
        min_value=0,
        max_digits=12,
        decimal_places=2,
    )
    labor_hours = forms.DecimalField(
        min_value=0,
        max_digits=10,
        decimal_places=2,
    )
    labor_hour_cost = forms.DecimalField(
        min_value=0,
        max_digits=10,
        decimal_places=2,
    )
    print_colors = forms.JSONField(required=False)
    material = forms.ModelChoiceField(
        queryset=CardboardPriceListItem.objects.none(),
        error_messages={
            "invalid_choice": (
                "Materiał nie jest dostępny w dacie wyceny."
            ),
        },
    )

    material_price_manual = forms.BooleanField(
        required=False,
    )

    def __init__(
            self,
            *args,
            quotation_date,
            **kwargs,
    ):
        super().__init__(*args, **kwargs)

        self.fields["material"].queryset = available_materials(
            quotation_date
        )

        self.fields["material_price"].required = False

    def clean_print_colors(self):
        colors = self.cleaned_data.get("print_colors")

        if colors is None:
            colors = []

        if not isinstance(colors, list) or len(colors) > 100:
            raise forms.ValidationError(
                "Niepoprawna lista kolorów."
            )

        result = []

        for color in colors:
            if not isinstance(color, dict):
                raise forms.ValidationError(
                    "Niepoprawne dane koloru."
                )

            form = PrintColorForm(color)

            if not form.is_valid():
                raise forms.ValidationError(
                    "Uzupełnij kolor i nieujemne "
                    "zużycie w kg/1000 szt."
                )

            result.append(form.cleaned_data)

        return result