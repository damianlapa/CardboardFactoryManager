from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic.edit import FormView

from .forms import QuotationCreateForm, QuotationItemForm
from .services.create import create_quotation
from .services.dashboard import get_dashboard_context
from .services.detail import get_detail_context, get_item_formset, get_quotation
from .services.items import save_quotation_items
from .services.materials import search_materials
from django.http import JsonResponse

from .services.processes import (
    get_process_settings_context,
    save_process_settings,
)

from urllib.parse import urlencode

from django.urls import reverse

from .services.settings import (
    get_sheet_settings_context,
    save_sheet_settings,
)

from .services.sheet import calculate_sheet
from django.core.exceptions import ValidationError

from .services.auto_process import plan_quotation_process

from .quote_forms import QuotationLaborCostForm
from .services.items import save_quotation_with_items

from .pricing_forms import PriceCalculationForm
from .services.pricing import calculate_item_price
from .services.material_pricing import resolve_material_rate

from .quote_forms import (
    QuotationLaborCostForm,
    QuotationStatusForm,
    QuotationExtraCostsForm,
)


class QuotationDashboardView(LoginRequiredMixin, View):
    login_url = "login"
    template_name = "quotations/dashboard.html"

    def get(self, request):
        return render(request, self.template_name, get_dashboard_context(request.GET))


class QuotationCreateView(LoginRequiredMixin, FormView):
    login_url = "login"
    template_name = "quotations/create.html"
    form_class = QuotationCreateForm

    def form_valid(self, form):
        quotation = create_quotation(**form.cleaned_data)
        messages.success(self.request, f"Utworzono wycenę #{quotation.pk} dla firmy {quotation.customer.name}.")
        return redirect("quotations:detail", quotation_id=quotation.pk)


class QuotationDetailView(LoginRequiredMixin, View):
    login_url = "login"
    template_name = "quotations/detail.html"

    def get(self, request, quotation_id):
        quotation = get_quotation(quotation_id)
        formset = get_item_formset(quotation)

        return render(
            request,
            self.template_name,
            get_detail_context(quotation, formset),
        )

    def post(self, request, quotation_id):
        quotation = get_quotation(quotation_id)

        cost_form = QuotationLaborCostForm(request.POST)
        status_form = QuotationStatusForm(request.POST)

        cost_valid = cost_form.is_valid()
        status_valid = status_form.is_valid()

        quotation.labor_hour_cost = (
            cost_form.cleaned_data["labor_hour_cost"]
            if cost_valid
            else None
        )

        formset = get_item_formset(
            quotation,
            request.POST,
        )

        items_valid = formset.is_valid()

        if cost_valid and status_valid and items_valid:
            save_quotation_with_items(
                quotation=quotation,
                formset=formset,
                labor_hour_cost=(
                    cost_form.cleaned_data["labor_hour_cost"]
                ),
                status=status_form.cleaned_data["status"],
            )

            messages.success(request, "Zapisano wycenę.")

            return redirect(
                "quotations:detail",
                quotation_id=quotation.pk,
            )

        return render(
            request,
            self.template_name,
            get_detail_context(
                quotation,
                formset,
                labor_hour_cost_form=cost_form,
                status_form=status_form,
            ),
        )


class QuotationMaterialSearchView(LoginRequiredMixin, View):
    login_url = "login"

    def get(self, request, quotation_id):
        quotation = get_quotation(quotation_id)

        return JsonResponse(
            search_materials(
                request.GET,
                quotation_date=quotation.date,
            )
        )


class QuotationSettingsView(LoginRequiredMixin, View):
    login_url = "login"
    template_name = "quotations/settings.html"

    def get(self, request):
        context = get_sheet_settings_context(
            request.GET,
        )

        return render(
            request,
            self.template_name,
            context,
        )

    def post(self, request):
        context = get_sheet_settings_context(
            request.POST,
            data=request.POST,
        )

        if save_sheet_settings(context):
            messages.success(
                request,
                "Zapisano dodatki dla wybranego FEFCO.",
            )

            query = urlencode({
                "packaging_type": (
                    context["packaging_type"].pk
                ),
            })

            return redirect(
                f"{reverse('quotations:settings')}?{query}"
            )

        return render(
            request,
            self.template_name,
            context,
        )


class QuotationSheetCalculationView(LoginRequiredMixin, View):
    login_url = "login"

    def get(self, request):
        return JsonResponse(
            calculate_sheet(request.GET)
        )


class QuotationProcessSettingsView(LoginRequiredMixin, View):
    login_url = "login"
    template_name = "quotations/process_settings.html"

    def get(self, request):
        context = get_process_settings_context(
            params=request.GET,
        )

        return render(
            request,
            self.template_name,
            context,
        )

    def post(self, request):
        context = get_process_settings_context(
            params=request.POST,
            data=request.POST,
        )

        if save_process_settings(context):
            messages.success(
                request,
                "Zapisano ustawienia procesu.",
            )

            query = urlencode({
                "process": context["process_code"],
            })

            return redirect(
                f"{reverse('quotations:process_settings')}?{query}"
            )

        return render(
            request,
            self.template_name,
            context,
        )


class QuotationAutoProcessView(LoginRequiredMixin, View):
    login_url = "login"

    def get(self, request):
        try:
            result = plan_quotation_process(request.GET)

        except ValidationError as exc:
            return JsonResponse({
                "ok": False,
                "message": " ".join(exc.messages),
            })

        return JsonResponse({
            "ok": True,
            **result,
        })


class QuotationPriceCalculationView(LoginRequiredMixin, View):
    login_url = "login"

    def post(self, request, quotation_id):
        quotation = get_quotation(quotation_id)

        form = PriceCalculationForm(
            request.POST,
            quotation_date=quotation.date,
        )

        extra_form = QuotationExtraCostsForm(request.POST)

        price_valid = form.is_valid()
        extra_valid = extra_form.is_valid()

        if not price_valid or not extra_valid:
            errors = [
                *form.errors.get("material", []),
                *extra_form.errors.get("extra_costs", []),
            ]

            return JsonResponse({
                "ok": False,
                "message": (
                    " ".join(errors)
                    or "Sprawdź dane potrzebne do obliczenia ceny."
                ),
            })

        data = dict(form.cleaned_data)

        material = data.pop("material")
        manual = data.pop("material_price_manual")

        data["extra_costs"] = (
            extra_form.cleaned_data["extra_costs"]
        )

        try:
            source = resolve_material_rate(
                material=material,
                quotation_date=quotation.date,
                quantity=data["quantity"],
                products_per_sheet=data["products_per_sheet"],
                sheet_width=data["sheet_width"],
                sheet_length=data["sheet_length"],
                manual=manual,
                manual_price=data.get("material_price"),
            )

            data["material_price"] = source["price"]

            result = calculate_item_price(**data)

        except ValidationError as exc:
            return JsonResponse({
                "ok": False,
                "message": " ".join(exc.messages),
            })

        return JsonResponse({
            "ok": True,
            **result,
            "material_price": format(source["price"], ".2f"),
            "material_area_m2": format(source["area_m2"], "f"),
            "material_tier": source["tier_label"],
        })
