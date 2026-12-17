from django.conf import settings
from django.db import models
from django.db.models import Q, Sum, Count


class Inventory(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_CONFIRMED = "confirmed"
    STATUS_CHOICES = (
        (STATUS_DRAFT, "W trakcie"),
        (STATUS_CONFIRMED, "Zakończona"),
    )

    name = models.CharField(max_length=200)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="created_inventories",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="confirmed_inventories", null=True, blank=True,
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["status"], condition=Q(status="draft"),
                name="one_draft_inventory",
            ),
        ]
        verbose_name = "inwentaryzacja"
        verbose_name_plural = "inwentaryzacje"

    def __str__(self):
        return self.name

    def totals(self):
        result = self.items.aggregate(
            units_count=Count("id"),
            palettes_count=Sum("palette_quantity"),
            total_quantity=Sum("quantity"),
        )
        return {key: value or 0 for key, value in result.items()}


class InventoryItem(models.Model):
    inventory = models.ForeignKey(
        Inventory, on_delete=models.CASCADE, related_name="items",
    )
    # Tak jak w ShipmentUnitHistory: zachowujemy historię po usunięciu jednostki.
    shipment_unit = models.ForeignKey(
        "warehouse.ShipmentUnit", on_delete=models.SET_NULL,
        related_name="inventory_items", null=True, blank=True,
    )
    shipment_unit_original_id = models.PositiveBigIntegerField()
    order = models.ForeignKey("warehouse.Order", on_delete=models.PROTECT)
    product = models.ForeignKey(
        "warehouse.Product", on_delete=models.PROTECT, null=True, blank=True,
    )
    customer = models.ForeignKey(
        "warehousemanager.Buyer", on_delete=models.PROTECT,
        null=True, blank=True,
    )
    palette = models.ForeignKey(
        "warehouse.Palette", on_delete=models.PROTECT, null=True, blank=True,
    )

    # Migawka opisów i ilości: późniejsze zmiany źródła nie zmienią wyniku spisu.
    order_name = models.CharField(max_length=255)
    product_name = models.CharField(max_length=255)
    customer_name = models.CharField(max_length=255)
    palette_name = models.CharField(max_length=255, blank=True)
    label_quantity = models.PositiveIntegerField()
    label_palette_quantity = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField()
    palette_quantity = models.PositiveIntegerField()

    scanned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="scanned_inventory_items",
    )
    scanned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scanned_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["inventory", "shipment_unit_original_id"],
                name="unique_unit_in_inventory",
            ),
        ]
        verbose_name = "pozycja inwentaryzacji"
        verbose_name_plural = "pozycje inwentaryzacji"

    def __str__(self):
        return f"Spis #{self.inventory_id} / jednostka #{self.shipment_unit_original_id}"
