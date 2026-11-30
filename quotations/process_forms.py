from django import forms

from .models import (
    QuotationProcessProfile,
    QuotationProcessFluteRule,
)


PROCESS_CHOICES = (
    ("ROTATION_NO_PRINT", "Rotacja — bez nadruku"),
    ("ROTATION_PRINT", "Rotacja — z nadrukiem"),
    ("DIECUT_ROTATION", "Rotacja - wykrojnik"),
    ("SLOTTER", "Sloter"),
    ("DIECUT_SMALL", "Tygiel mały"),
    ("DIECUT_LARGE", "Tygiel duży"),
    ("STRIPPING", "Obrywanie"),
    ("GLUER_AUTO", "Sklejarka"),
    ("GLUER_SEMI_AUTO", "Sklejarka półautomatyczna"),
    ("GLUING_MANUAL", "Klejenie ręczne"),
)


class ProcessSelectForm(forms.Form):
    process = forms.ChoiceField(
        label="Proces / operacja",
        choices=PROCESS_CHOICES,
    )


class ProcessProfileForm(forms.ModelForm):
    setup_per_pass = forms.TypedChoiceField(
        label="Przygotowanie bazowe",
        choices=[
            ("", "— Wybierz —"),
            ("False", "Raz na zlecenie"),
            ("True", "Przy każdym przelocie"),
        ],
        coerce=lambda value: value == "True",
    )

    first_batch_per_pass = forms.TypedChoiceField(
        label="Pierwsza partia",
        choices=[
            ("", "— Wybierz —"),
            ("False", "Tylko raz"),
            ("True", "Przy każdym przelocie"),
        ],
        coerce=lambda value: value == "True",
    )

    class Meta:
        model = QuotationProcessProfile
        fields = (
            "work_station",
            "quantity_basis",
            "setup_minutes",
            "setup_workers",
            "run_workers",
            "first_batch_quantity",
            "full_speed_area",
            "min_speed_area",
            "setup_per_color_minutes",
            "setup_per_pass",
            "first_batch_per_pass",
        )
        labels = {
            "work_station": "Stanowisko produkcyjne",
            "quantity_basis": "Wydajność liczona dla",
            "setup_per_color_minutes": (
                "Dodatkowe przygotowanie na kolor (min)"
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["work_station"].required = True

        self.fields["work_station"].queryset = (
            self.fields["work_station"].queryset
            .order_by("name")
        )

        if self.instance.code == "ROTATION_PRINT":
            self.fields["setup_per_color_minutes"].required = True

        else:
            for name in (
                "setup_per_color_minutes",
                "setup_per_pass",
                "first_batch_per_pass",
            ):
                self.fields.pop(name)

        if self.instance.code in (
            "ROTATION_PRINT",
            "ROTATION_NO_PRINT",
        ):
            self.fields["quantity_basis"].disabled = True
            self.initial["quantity_basis"] = "SHEETS"

    def clean(self):
        data = super().clean()

        start = data.get("full_speed_area")
        end = data.get("min_speed_area")

        if (
            start is not None
            and end is not None
            and end <= start
        ):
            self.add_error(
                "min_speed_area",
                "Ten próg musi być większy "
                "od progu pełnego tempa.",
            )

        return data


class ProcessFluteRuleForm(forms.ModelForm):
    class Meta:
        model = QuotationProcessFluteRule
        fields = (
            "first_batch_minutes",
            "max_speed",
            "min_speed",
        )

    def clean(self):
        data = super().clean()

        maximum = data.get("max_speed")
        minimum = data.get("min_speed")

        if (
            maximum is not None
            and minimum is not None
            and minimum > maximum
        ):
            self.add_error(
                "min_speed",
                "Minimalne tempo nie może "
                "przekraczać pełnego tempa.",
            )

        return data