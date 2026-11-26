from django.db import transaction

from ..models import Quotation, QuotationCustomer


def get_default_labor_hour_cost():
    return (
        Quotation.objects
        .exclude(labor_hour_cost__isnull=True)
        .order_by("-pk")
        .values_list("labor_hour_cost", flat=True)
        .first()
    )


@transaction.atomic
def create_quotation(
    *,
    customer,
    new_customer_name,
    date,
    labor_hour_cost,
):
    if not customer:
        customer = QuotationCustomer.objects.create(
            name=new_customer_name,
        )

    quotation = Quotation(
        customer=customer,
        date=date,
        labor_hour_cost=labor_hour_cost,
    )

    quotation.full_clean()
    quotation.save()

    return quotation