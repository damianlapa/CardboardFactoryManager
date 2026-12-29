from collections import defaultdict

from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views import View

from warehouse.models import Shipment, ShipmentUnit, Warehouse, WarehouseStock


FINISHED_GOODS_WAREHOUSES = ("MAGAZYN WYROBÓW GOTOWYCH", "MAGAZYN WYPRZEDAŻOWY")
POLISH_LETTERS = {
    "ą": ("a", 1), "ć": ("c", 1), "ę": ("e", 1), "ł": ("l", 1),
    "ń": ("n", 1), "ó": ("o", 1), "ś": ("s", 1),
    "ź": ("z", 1), "ż": ("z", 2),
}


def alphabetical_key(name):
    letters = (POLISH_LETTERS.get(letter, (letter, 0)) for letter in name.casefold())
    return tuple(letters), name


class ShipmentUnitStockView(LoginRequiredMixin, View):
    login_url = reverse_lazy("login")
    template_name = "warehouse/modern/customer_stock/shipment_unit_stock.html"

    def get(self, request):
        warehouses = list(Warehouse.objects.filter(name__in=FINISHED_GOODS_WAREHOUSES))
        stocks_by_name = defaultdict(list)
        for stock in (
            WarehouseStock.objects.filter(
                warehouse__in=warehouses,
                stock__stock_type__stock_type="product",
                stock__stock_type__unit="PIECE",
            )
            .select_related("stock")
            .order_by("warehouse_id", "pk")
        ):
            stocks_by_name[stock.stock.name].append(stock)

        units = ShipmentUnit.objects.order_by("-created", "-pk").values(
            "pk", "customer_id", "customer__name", "product_id", "product__name",
            "order_id", "order__customer_id", "order__customer__name",
            "order__product_id", "order__product__name", "order__name",
            "order__order_id", "order__provider__name", "palette__name",
            "created", "quantity", "palette_quantity",
            "shipment_items__shipment_id", "shipment_items__shipment__status",
        )
        customers = {}
        product_totals = {}
        unassigned_units_count = 0
        unassigned_quantity = 0
        shipment_statuses = dict(Shipment.STATUS_CHOICES)

        for unit in units.iterator(chunk_size=2000):
            customer_id = unit["customer_id"] or unit["order__customer_id"]
            customer_name = unit["customer__name"] or unit["order__customer__name"]
            product_id = unit["product_id"] or unit["order__product_id"]
            product_name = unit["product__name"] or unit["order__product__name"]
            display_name = product_name or unit["order__name"] or "Towar bez nazwy"
            shipment_status = unit["shipment_items__shipment__status"]
            status_label = shipment_statuses.get(shipment_status, "Bez wysyłki")
            in_stock = shipment_status != Shipment.STATUS_CONFIRMED

            customer = customers.setdefault(
                customer_id, {"name": customer_name, "products": {}}
            )
            group = customer["products"].setdefault(
                (product_id, display_name),
                {"name": display_name, "product_id": product_id, "quantity": 0, "units": []},
            )
            group["units"].append({
                "id": unit["pk"],
                "order_pk": unit["order_id"],
                "order_number": unit["order__order_id"],
                "provider": unit["order__provider__name"],
                "palette": unit["palette__name"],
                "created": unit["created"],
                "quantity": unit["quantity"],
                "palette_quantity": unit["palette_quantity"],
                "shipment_id": unit["shipment_items__shipment_id"],
                "status": status_label,
                "in_stock": in_stock,
            })

            if in_stock:
                group["quantity"] += unit["quantity"]
                if product_id is None:
                    unassigned_units_count += 1
                    unassigned_quantity += unit["quantity"]
                else:
                    total = product_totals.setdefault(
                        product_name, {"quantity": 0, "product_id": product_id}
                    )
                    total["quantity"] += unit["quantity"]

        stock_names = {
            name for name, stocks in stocks_by_name.items()
            if any(stock.quantity > 0 for stock in stocks)
        }
        comparison = []
        comparison_ids = set()
        for name in sorted(product_totals.keys() | stock_names, key=alphabetical_key):
            total = product_totals.get(name)
            stocks = stocks_by_name.get(name, [])
            packed = total["quantity"] if total else 0
            warehouse_quantity = sum(stock.quantity for stock in stocks)
            difference = packed - warehouse_quantity
            if not warehouses:
                status = "Brak magazynu"
                status_class = "warning"
            elif not stocks:
                status = "Brak pozycji magazynowej"
                status_class = "warning"
            elif total is None:
                status = "Brak jednostek do porównania"
                status_class = "warning"
            elif difference:
                status = "Rozbieżność"
                status_class = "warning"
            else:
                status = "Zgodne"
                status_class = "ok"

            if total:
                comparison_ids.add(total["product_id"])
            comparison.append({
                "name": name,
                "product_id": total["product_id"] if total else None,
                "packed": packed,
                "stocks": stocks,
                "warehouse_quantity": warehouse_quantity if stocks else None,
                "difference": difference if stocks else None,
                "status": status,
                "status_class": status_class,
            })

        customer_groups = sorted(customers.values(), key=lambda row: alphabetical_key(row["name"]))
        for customer in customer_groups:
            customer["products"] = sorted(
                customer["products"].values(), key=lambda row: alphabetical_key(row["name"])
            )
            for product in customer["products"]:
                product["has_comparison"] = product["product_id"] in comparison_ids

        return render(request, self.template_name, {
            "customers": customer_groups,
            "comparison": comparison,
            "warehouse_name": FINISHED_GOODS_WAREHOUSES,
            "warehouse_found": bool(warehouses),
            "unassigned_units_count": unassigned_units_count,
            "unassigned_quantity": unassigned_quantity,
        })
