from decimal import Decimal

from django import forms

from .models import Quotation
from .services.extra_costs import normalize_extra_costs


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


class QuotationStatusForm(forms.Form):
    status = forms.ChoiceField(
        label="Status wyceny",
        choices=Quotation.Status.choices,
    )


class QuotationExtraCostsForm(forms.Form):
    extra_costs = forms.JSONField(
        required=False,
        initial=list,
    )

    def clean_extra_costs(self):
        return normalize_extra_costs(
            self.cleaned_data.get("extra_costs")
        )
