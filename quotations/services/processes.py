from django.db import transaction

from ..models import (
    QuotationProcessProfile,
    QuotationProcessFluteRule,
)
from ..process_forms import (
    PROCESS_CHOICES,
    ProcessSelectForm,
    ProcessProfileForm,
    ProcessFluteRuleForm,
)
from .process_time import (
    calculate_process_time,
    rotation_pass_count,
)


FLUTES = ("B", "C", "E", "EB", "BC")

DEFAULT_PROCESS = "ROTATION_NO_PRINT"


def get_process_settings_context(params=None, data=None):
    selector = ProcessSelectForm(
        params or {"process": DEFAULT_PROCESS}
    )

    context = {
        "selector": selector,
        "profile_form": None,
        "rows": [],
    }

    if not selector.is_valid():
        return context

    code = selector.cleaned_data["process"]

    profile = (
        QuotationProcessProfile.objects
        .prefetch_related("flute_rules")
        .filter(code=code)
        .first()
    )

    initial = {}

    if profile is None and code != DEFAULT_PROCESS:
        initial = {
            "setup_minutes": None,
            "setup_workers": None,
            "run_workers": None,
            "first_batch_quantity": (
                100 if code == "ROTATION_PRINT" else 0
            ),
            "quantity_basis": (
                "PRODUCTS"
                if code.startswith("GLU")
                else "SHEETS"
            ),
            "setup_per_pass": None,
            "first_batch_per_pass": None,
        }

    profile_form = ProcessProfileForm(
        data=data,
        instance=(
            profile
            or QuotationProcessProfile(code=code)
        ),
        initial=initial,
        prefix="profile",
    )

    existing = (
        {
            rule.flute: rule
            for rule in profile.flute_rules.all()
        }
        if profile
        else {}
    )

    rows = []

    for flute in FLUTES:
        rule = existing.get(flute)

        if rule is None:
            if code == DEFAULT_PROCESS:
                fast = flute in ("B", "C", "E")

                rule = QuotationProcessFluteRule(
                    flute=flute,
                    first_batch_minutes=10 if fast else 15,
                    max_speed=4000 if fast else 2000,
                    min_speed=1000 if fast else 500,
                )

            else:
                rule = QuotationProcessFluteRule(
                    flute=flute,
                )

        rows.append({
            "flute": flute,
            "form": ProcessFluteRuleForm(
                data=data,
                instance=rule,
                prefix=f"flute-{flute}",
            ),
        })

    unit_label = {
        "SHEETS": "ark./h",
        "PRODUCTS": "szt./h",
    }.get(
        profile_form["quantity_basis"].value(),
        "jedn./h",
    )

    context.update({
        "process_code": code,
        "process_name": dict(PROCESS_CHOICES)[code],
        "profile_form": profile_form,
        "rows": rows,
        "unit_label": unit_label,
    })

    return context


@transaction.atomic
def save_process_settings(context):
    if context["profile_form"] is None:
        return False

    valid = [
        context["profile_form"].is_valid(),
    ] + [
        row["form"].is_valid()
        for row in context["rows"]
    ]

    if not all(valid):
        return False

    profile, _ = (
        QuotationProcessProfile.objects.update_or_create(
            code=context["process_code"],
            defaults=context["profile_form"].cleaned_data,
        )
    )

    for row in context["rows"]:
        QuotationProcessFluteRule.objects.update_or_create(
            profile=profile,
            flute=row["flute"],
            defaults=row["form"].cleaned_data,
        )

    return True


def calculate_rotation_time(
    *,
    quantity,
    sheet_width,
    sheet_length,
    flute,
):
    # Zachowanie zgodności z dotychczasową funkcją.
    return calculate_process_time(
        process_code=DEFAULT_PROCESS,
        sheet_quantity=quantity,
        product_quantity=quantity,
        sheet_width=sheet_width,
        sheet_length=sheet_length,
        flute=flute,
    )