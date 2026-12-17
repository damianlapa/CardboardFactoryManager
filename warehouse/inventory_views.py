from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View

from warehousemanager.models import LocalSetting
from warehouse.models import Inventory, InventoryItem, ShipmentItem, ShipmentUnit
from warehouse.views import ShipmentUnitLoadingScanView


def is_inventory_mode(user):
    if not user.is_authenticated:
        return False

    setting = LocalSetting.objects.filter(name="inventory_users").first()
    usernames = {
        name.strip()
        for name in str(setting.value or "").split(",")
        if name.strip()
    } if setting else set()
    return user.get_username() in usernames


class InventoryAwareLoadingScanView(ShipmentUnitLoadingScanView):
    """Obsługuje dotychczasowe URL i token QR, bez zmiany kodu załadunku."""

    def get(self, request, token):
        if is_inventory_mode(request.user):
            return redirect("warehouse:inventory-scan", token=token)
        return super().get(request, token)

    def post(self, request, token):
        if is_inventory_mode(request.user):
            # Stary formularz załadunku nie może zapisać wysyłki.
            messages.info(request, "Włączono tryb inwentaryzacji. Potwierdź jednostkę w spisie.")
            return redirect("warehouse:inventory-scan", token=token)
        return super().post(request, token)


class InventoryScanForm(forms.Form):
    inventory_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    quantity = forms.IntegerField(label="Rzeczywista liczba sztuk", min_value=0, max_value=2147483647)
    palette_quantity = forms.IntegerField(label="Rzeczywista liczba palet", min_value=0, max_value=2147483647)


class InventoryStartForm(forms.Form):
    name = forms.CharField(label="Nazwa inwentaryzacji", max_length=200)


def active_inventory():
    return Inventory.objects.filter(status=Inventory.STATUS_DRAFT).first()


class InventoryScanView(ShipmentUnitLoadingScanView):
    template_name = "warehouse/inventory_scan.html"

    def _render(self, request, unit, token, form=None):
        inventory = active_inventory()
        existing_item = None
        totals = None
        if inventory:
            existing_item = inventory.items.filter(shipment_unit_original_id=unit.pk).first()
            totals = inventory.totals()
            if form is None:
                form = InventoryScanForm(initial={
                    "inventory_id": inventory.pk,
                    "quantity": unit.quantity,
                    "palette_quantity": unit.palette_quantity,
                })

        shipment_item = (
            ShipmentItem.objects.select_related("shipment")
            .filter(shipment_unit=unit).first()
        )

        return render(request, self.template_name, {
            "inventory": inventory,
            "shipment_unit": unit,
            "order": unit.order,
            "existing_item": existing_item,
            "shipment_item": shipment_item,
            "totals": totals,
            "token": token,
            "form": form,
        })

    def get(self, request, token):
        if not is_inventory_mode(request.user):
            raise PermissionDenied("Nie masz włączonego trybu inwentaryzacji.")
        return self._render(request, self.get_shipment_unit(token), token)

    def post(self, request, token):
        if not is_inventory_mode(request.user):
            # Nie przekierowujemy POST do normalnego załadunku.
            raise PermissionDenied("Tryb inwentaryzacji został wyłączony.")

        unit = self.get_shipment_unit(token)  # oryginalny podpis i salt
        form = InventoryScanForm(request.POST)
        if not form.is_valid():
            return self._render(request, unit, token, form)

        with transaction.atomic():
            # ID pochodzi z formularza. Jeżeli spis został zamknięty w międzyczasie,
            # nie dopisujemy pozycji do kolejnej inwentaryzacji.
            inventory = (
                Inventory.objects.select_for_update()
                .filter(pk=form.cleaned_data["inventory_id"], status=Inventory.STATUS_DRAFT)
                .first()
            )
            if inventory is None:
                messages.warning(request, "Ten spis nie jest już aktywny. Zeskanuj ponownie.")
                return redirect("warehouse:inventory-scan", token=token)

            # Bez select_related() na opcjonalnych FK w zapytaniu blokującym.
            unit = get_object_or_404(ShipmentUnit.objects.select_for_update(), pk=unit.pk)
            order = unit.order
            product = unit.product or order.product
            customer = unit.customer or order.customer
            palette = unit.palette

            item, created = InventoryItem.objects.get_or_create(
                inventory=inventory,
                shipment_unit_original_id=unit.pk,
                defaults={
                    "shipment_unit": unit,
                    "order": order,
                    "product": product,
                    "customer": customer,
                    "palette": palette,
                    "order_name": str(order),
                    "product_name": str(product) if product else f"{order.name} (bez Product)",
                    "customer_name": str(customer) if customer else "—",
                    "palette_name": str(palette) if palette else "",
                    "label_quantity": unit.quantity,
                    "label_palette_quantity": unit.palette_quantity,
                    "quantity": form.cleaned_data["quantity"],
                    "palette_quantity": form.cleaned_data["palette_quantity"],
                    "scanned_by": request.user,
                },
            )

        if created:
            messages.success(request, f"Dodano jednostkę #{unit.pk} do spisu #{inventory.pk}.")
        else:
            messages.info(request, f"Jednostka #{unit.pk} została już policzona; nie zmieniono ilości.")

        return redirect("warehouse:inventory-scan", token=token)


def can_view_inventory(user):
    return is_inventory_mode(user) or any(
        user.has_perm(permission) for permission in (
            "warehouse.view_inventory", "warehouse.add_inventory",
            "warehouse.change_inventory",
        )
    )


class InventoryAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    login_url = reverse_lazy("login")

    def test_func(self):
        return can_view_inventory(self.request.user)


class InventoryListView(InventoryAccessMixin, View):
    def get(self, request):
        inventories = Inventory.objects.annotate(
            units_count=Count("items"),
            palettes_count=Sum("items__palette_quantity"),
            total_quantity=Sum("items__quantity"),
        ).select_related("created_by", "confirmed_by")

        return render(request, "warehouse/inventory_list.html", {
            "inventories": inventories,
            "active_inventory": active_inventory(),
            "form": InventoryStartForm(),
        })


class InventoryStartView(LoginRequiredMixin, UserPassesTestMixin, View):
    login_url = reverse_lazy("login")

    def test_func(self):
        return self.request.user.has_perm("warehouse.add_inventory")

    def post(self, request):
        form = InventoryStartForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Podaj nazwę inwentaryzacji (maks. 200 znaków).")
            return redirect("warehouse:inventory-list")

        if active_inventory():
            messages.warning(request, "Inna inwentaryzacja jest już aktywna.")
            return redirect("warehouse:inventory-list")

        try:
            with transaction.atomic():
                inventory = Inventory.objects.create(
                    name=form.cleaned_data["name"], created_by=request.user,
                )
        except IntegrityError:
            if active_inventory():
                messages.warning(request, "Inna inwentaryzacja jest już aktywna.")
                return redirect("warehouse:inventory-list")
            raise

        messages.success(request, "Rozpoczęto inwentaryzację.")
        return redirect("warehouse:inventory-detail", inventory_id=inventory.pk)


class InventoryDetailView(InventoryAccessMixin, View):
    def get(self, request, inventory_id):
        inventory = get_object_or_404(Inventory, pk=inventory_id)
        items = inventory.items.select_related("scanned_by")
        summary = (
            inventory.items.values("customer_id", "customer_name", "product_id", "product_name")
            .annotate(
                units_count=Count("id"),
                palettes_count=Sum("palette_quantity"),
                total_quantity=Sum("quantity"),
            )
            .order_by("customer_name", "product_name", "customer_id", "product_id")
        )

        return render(request, "warehouse/inventory_detail.html", {
            "inventory": inventory,
            "items": items,
            "summary": summary,
            "totals": inventory.totals(),
        })


class InventoryFinishView(LoginRequiredMixin, UserPassesTestMixin, View):
    login_url = reverse_lazy("login")

    def test_func(self):
        return self.request.user.has_perm("warehouse.change_inventory")

    def post(self, request, inventory_id):
        with transaction.atomic():
            inventory = get_object_or_404(Inventory.objects.select_for_update(), pk=inventory_id)
            if inventory.status == Inventory.STATUS_DRAFT:
                inventory.status = Inventory.STATUS_CONFIRMED
                inventory.confirmed_at = timezone.now()
                inventory.confirmed_by = request.user
                inventory.save(update_fields=["status", "confirmed_at", "confirmed_by"])
                messages.success(request, "Zakończono inwentaryzację. Stan magazynowy nie został zmieniony.")
            else:
                messages.info(request, "Inwentaryzacja jest już zakończona.")

        return redirect("warehouse:inventory-detail", inventory_id=inventory_id)


class InventoryItemDeleteView(LoginRequiredMixin, UserPassesTestMixin, View):
    login_url = reverse_lazy("login")

    def test_func(self):
        return self.request.user.has_perm("warehouse.delete_inventoryitem")

    def post(self, request, inventory_id, item_id):
        with transaction.atomic():
            inventory = get_object_or_404(Inventory.objects.select_for_update(), pk=inventory_id)
            if inventory.status != Inventory.STATUS_DRAFT:
                messages.error(request, "Nie można zmieniać zakończonego spisu.")
            else:
                item = get_object_or_404(inventory.items, pk=item_id)
                item.delete()
                messages.success(request, "Usunięto pozycję z inwentaryzacji.")

        return redirect("warehouse:inventory-detail", inventory_id=inventory_id)
