from django.shortcuts import get_object_or_404

from orders.models import CardboardPriceListItem
from production.models import WorkStation

from ..forms import QuotationItemFormSet
from ..models import Quotation
from .materials import material_label
from ..quote_forms import QuotationLaborCostForm
from ..quote_forms import (
    QuotationLaborCostForm,
    QuotationStatusForm,
)

def get_quotation(quotation_id):
    return get_object_or_404(
        Quotation.objects.select_related("customer"),
        pk=quotation_id,
    )


def get_item_formset(quotation, data=None):
    queryset = (
        quotation.items
        .select_related(
            "material__cardboard",
            "material__price_list__provider",
        )
        .prefetch_related("work_entries", "print_colors")
        .order_by("position", "pk")
    )

    return QuotationItemFormSet(
        data=data,
        instance=quotation,
        prefix="items",
        queryset=queryset,
        form_kwargs={
            "quotation": quotation,
        },
    )


def get_detail_context(quotation, formset, labor_hour_cost_form=None, status_form=None,):
    material_ids = []

    for form in formset:
        value = str(form["material"].value())

        if (
            value.isascii()
            and value.isdecimal()
            and len(value) <= 18
        ):
            material_ids.append(value)

    materials = (
        CardboardPriceListItem.objects
        .filter(pk__in=material_ids)
        .select_related(
            "cardboard",
            "price_list__provider",
        )
    )

    labels = {
        str(item.pk): item.cardboard.index
        for item in materials
    }

    for form in formset:
        form.material_label = labels.get(
            str(form["material"].value()),
            "Wybierz materiał",
        )

    if labor_hour_cost_form is None:
        labor_hour_cost_form = QuotationLaborCostForm(
            initial={
                "labor_hour_cost": quotation.labor_hour_cost,
            },
        )

    if status_form is None:
        status_form = QuotationStatusForm(
            initial={
                "status": quotation.status,
            },
        )

    return {
        "quotation": quotation,
        "formset": formset,
        "workstations": list(
            WorkStation.objects
            .order_by("name")
            .values("id", "name")
        ),
        "labor_hour_cost_form": labor_hour_cost_form,
        "status_form": status_form,
    }