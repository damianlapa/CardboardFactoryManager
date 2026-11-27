from django.db import transaction

from ..models import (
    QuotationPrintColor,
    QuotationWorkEntry,
)


def sum_work_hours(entries):
    from .pricing import sum_labor_hours

    return sum_labor_hours(entries)


@transaction.atomic
def save_quotation_items(formset):
    for form in formset.deleted_forms:
        if form.instance.pk:
            form.instance.delete()

    for position, form in enumerate(
        formset.ordered_forms,
        start=1,
    ):
        item = form.instance

        changed = (
            form.has_changed()
            or getattr(form, "auto_process_changed", False)
        )

        if not changed:
            if item.position != position:
                item.position = position
                item.save(update_fields=["position"])

            continue

        item = form.save(commit=False)
        item.quotation = formset.instance
        item.position = position
        item.save()

        item.work_entries.all().delete()

        QuotationWorkEntry.objects.bulk_create([
            QuotationWorkEntry(
                item=item,
                work_station_id=entry["work_station"],
                employees=entry["employees"],
                hours=entry["hours"],
            )
            for entry in form.cleaned_data["work_entries"]
        ])

        item.print_colors.all().delete()

        QuotationPrintColor.objects.bulk_create([
            QuotationPrintColor(
                item=item,
                **color,
            )
            for color in form.cleaned_data["print_colors"]
        ])


@transaction.atomic
def save_quotation_with_items(
    quotation,
    formset,
    labor_hour_cost,
    status,
):
    quotation.labor_hour_cost = labor_hour_cost
    quotation.status = status
    quotation.full_clean()

    quotation.save(
        update_fields=[
            "labor_hour_cost",
            "status",
        ],
    )

    save_quotation_items(formset)