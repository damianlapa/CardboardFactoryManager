from decimal import Decimal

from django import forms


class QuotationLaborCostForm(forms.Form):
    labor_hour_cost = forms.DecimalField(
        label="Koszt roboczogodziny (PLN/rbh)",
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
        widget=forms.NumberInput(attrs={
            "min": "0",
            "step": "0.01",
            "aria-describedby": "id_labor_hour_cost_errors",
        }),
    )