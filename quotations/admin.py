from django import forms
from django.contrib import admin

from .models import (
    FefcoType,
    Quotation,
    QuotationCustomer,
    QuotationItem,
    QuotationPrintColor,
    QuotationProcessFluteRule,
    QuotationProcessProfile,
    QuotationSheetRule,
    QuotationWorkEntry,
)
from .services.extra_costs import normalize_extra_costs


class QuotationItemAdminForm(forms.ModelForm):
    class Meta:
        model = QuotationItem
        fields = "__all__"
        widgets = {
            "extra_costs": forms.Textarea(
                attrs={
                    "rows": 6,
                    "cols": 80,
                },
            ),
        }

    def clean_extra_costs(self):
        return normalize_extra_costs(
            self.cleaned_data.get("extra_costs")
        )


class QuotationItemInline(admin.TabularInline):
    model = QuotationItem
    extra = 0
    show_change_link = True
    can_delete = False

    fields = (
        "position",
        "packaging_type",
        "length",
        "width",
        "height",
        "quantity",
        "decision",
        "price",
    )

    readonly_fields = fields
    ordering = ("position", "pk")

    def has_add_permission(self, request, obj=None):
        return False


class QuotationWorkEntryInline(admin.TabularInline):
    model = QuotationWorkEntry
    extra = 0
    raw_id_fields = ("work_station",)

    fields = (
        "work_station",
        "employees",
        "hours",
    )


class QuotationPrintColorInline(admin.TabularInline):
    model = QuotationPrintColor
    extra = 0

    fields = (
        "color_name",
        "consumption_per_1000",
    )


class QuotationProcessFluteRuleInline(admin.TabularInline):
    model = QuotationProcessFluteRule
    extra = 0
    raw_id_fields = ("work_station",)

    fields = (
        "flute",
        "first_batch_minutes",
        "max_speed",
        "min_speed",
        "work_station",
        "quantity_basis",
        "setup_per_color_minutes",
        "setup_per_pass",
        "first_batch_per_pass",
    )


@admin.register(QuotationCustomer)
class QuotationCustomerAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
    )

    list_display_links = ("name",)
    search_fields = ("name",)
    ordering = ("name",)
    list_per_page = 50


@admin.register(FefcoType)
class FefcoTypeAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
    )

    search_fields = (
        "code",
        "name",
    )

    ordering = ("code",)
    list_per_page = 100


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer",
        "date",
        "status",
        "labor_hour_cost",
    )

    list_filter = (
        "status",
        "date",
    )

    search_fields = (
        "=pk",
        "customer__name",
    )

    autocomplete_fields = ("customer",)
    list_select_related = ("customer",)
    date_hierarchy = "date"
    ordering = ("-date", "-pk")
    list_per_page = 50

    fields = (
        "customer",
        "date",
        "status",
        "labor_hour_cost",
    )

    inlines = (QuotationItemInline,)


@admin.register(QuotationItem)
class QuotationItemAdmin(admin.ModelAdmin):
    form = QuotationItemAdminForm

    list_display = (
        "id",
        "quotation",
        "position",
        "packaging_type",
        "dimensions",
        "quantity",
        "decision",
        "hours",
        "price",
    )

    list_filter = (
        "decision",
        "quotation__status",
        "packaging_type",
        "hours_manual",
        "process_manual",
        "material_price_manual",
    )

    search_fields = (
        "=pk",
        "=quotation__pk",
        "quotation__customer__name",
        "packaging_type__code",
        "material__cardboard__index",
    )

    autocomplete_fields = (
        "quotation",
        "packaging_type",
    )

    raw_id_fields = ("material",)

    list_select_related = (
        "quotation",
        "quotation__customer",
        "packaging_type",
        "material",
        "material__cardboard",
    )

    ordering = (
        "-quotation_id",
        "position",
        "pk",
    )

    list_per_page = 50

    fieldsets = (
        (
            "Pozycja wyceny",
            {
                "fields": (
                    "quotation",
                    "position",
                    "decision",
                    "packaging_type",
                    ("length", "width", "height"),
                    "quantity",
                ),
            },
        ),
        (
            "Materiał i arkusz",
            {
                "fields": (
                    "material",
                    "products_per_sheet",
                    ("sheet_length", "sheet_width"),
                    "sheet_die_margin",
                    "material_price",
                    "material_price_manual",
                ),
            },
        ),
        (
            "Praca",
            {
                "fields": (
                    "hours",
                    "hours_manual",
                    "process_manual",
                ),
            },
        ),
        (
            "Dodatkowe koszty i cena",
            {
                "fields": (
                    "extra_costs",
                    "price",
                ),
                "description": (
                    "Dodatkowe koszty zapisuj jako listę JSON, "
                    'np. [{"name": "Transport", "amount": "100.00"}]. '
                    "Kwoty dotyczą całego nakładu."
                ),
            },
        ),
    )

    inlines = (
        QuotationWorkEntryInline,
        QuotationPrintColorInline,
    )

    @admin.display(description="L × W × H (mm)")
    def dimensions(self, obj):
        return f"{obj.length} × {obj.width} × {obj.height}"


@admin.register(QuotationSheetRule)
class QuotationSheetRuleAdmin(admin.ModelAdmin):
    list_display = (
        "packaging_type",
        "flute",
        "glue_flap",
        "length_allowance",
        "width_allowance",
    )

    list_filter = ("flute",)

    search_fields = (
        "packaging_type__code",
        "packaging_type__name",
    )

    autocomplete_fields = ("packaging_type",)
    list_select_related = ("packaging_type",)

    ordering = (
        "packaging_type__code",
        "flute",
    )


@admin.register(QuotationProcessProfile)
class QuotationProcessProfileAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "work_station",
        "quantity_basis",
        "setup_minutes",
        "setup_workers",
        "run_workers",
        "first_batch_quantity",
    )

    search_fields = ("code",)

    list_filter = (
        "quantity_basis",
        "setup_per_pass",
        "first_batch_per_pass",
    )

    raw_id_fields = ("work_station",)
    list_select_related = ("work_station",)
    ordering = ("code",)

    fieldsets = (
        (
            "Proces",
            {
                "fields": (
                    "code",
                    "work_station",
                    "quantity_basis",
                ),
            },
        ),
        (
            "Przygotowanie",
            {
                "fields": (
                    "setup_minutes",
                    "setup_workers",
                    "setup_per_color_minutes",
                    "setup_per_pass",
                ),
            },
        ),
        (
            "Produkcja",
            {
                "fields": (
                    "run_workers",
                    "first_batch_quantity",
                    "first_batch_per_pass",
                    "full_speed_area",
                    "min_speed_area",
                ),
            },
        ),
    )

    inlines = (QuotationProcessFluteRuleInline,)


@admin.register(QuotationProcessFluteRule)
class QuotationProcessFluteRuleAdmin(admin.ModelAdmin):
    list_display = (
        "profile",
        "flute",
        "first_batch_minutes",
        "max_speed",
        "min_speed",
        "work_station",
        "quantity_basis",
    )

    list_filter = (
        "flute",
        "profile",
        "quantity_basis",
    )

    search_fields = ("profile__code",)
    autocomplete_fields = ("profile",)
    raw_id_fields = ("work_station",)

    list_select_related = (
        "profile",
        "work_station",
    )

    ordering = (
        "profile__code",
        "flute",
    )


@admin.register(QuotationWorkEntry)
class QuotationWorkEntryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "item",
        "work_station",
        "employees",
        "hours",
    )

    search_fields = (
        "=item__pk",
        "=item__quotation__pk",
        "item__quotation__customer__name",
        "work_station__name",
    )

    autocomplete_fields = ("item",)
    raw_id_fields = ("work_station",)

    list_select_related = (
        "item",
        "item__packaging_type",
        "work_station",
    )

    ordering = ("-pk",)


@admin.register(QuotationPrintColor)
class QuotationPrintColorAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "item",
        "color_name",
        "consumption_per_1000",
    )

    search_fields = (
        "color_name",
        "=item__pk",
        "=item__quotation__pk",
        "item__quotation__customer__name",
    )

    autocomplete_fields = ("item",)

    list_select_related = (
        "item",
        "item__packaging_type",
    )

    ordering = ("-pk",)