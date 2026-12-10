# Spakowane towary i stan magazynu

Skopiuj katalog `warehouse` z paczki do katalogu projektu zawierającego aplikację `warehouse`. Paczka dodaje moduł widoku i szablon. Nie wymaga migracji.

W istniejącym `warehouse/urls.py` dodaj import:

```python
from warehouse.shipment_stock_views import ShipmentUnitStockView
```

Dopisz na końcu pliku:

```python
urlpatterns += [
    path(
        "shipment-units/stock/",
        ShipmentUnitStockView.as_view(),
        name="shipment-unit-stock",
    ),
]
```

Adres widoku to prefiks aplikacji `warehouse` ustawiony w głównym URLconf i ścieżka `shipment-units/stock/`. Widok jest dostępny dla zalogowanych użytkowników, tak jak obecna lista magazynów.

Żeby dodać wejście z listy magazynów, wstaw w części treści szablonu `warehouse/warehouse_list.html`:

```django
<a href="{% url 'warehouse:shipment-unit-stock' %}">Spakowane towary i stan magazynu</a>
```

## Zasady porównania

- Porównanie odejmuje `WarehouseStock.quantity` od sumy `ShipmentUnit.quantity` dla tego samego towaru. Wynik dodatni oznacza więcej sztuk na jednostkach, wynik ujemny oznacza większy stan magazynowy.
- Stan obejmuje pozycje typu `product` w jednostce `PIECE` z magazynu o nazwie `MAGAZYN WYROBÓW GOTOWYCH`. Dopasowanie po dokładnej nazwie `Product.name` = `Stock.name` odpowiada mechanizmowi używanemu w obecnym podglądzie magazynu. Pozycje magazynowe z dodatnim stanem są widoczne również wtedy, gdy pod tą nazwą nie ma jednostek.
- Potwierdzone wysyłki są widoczne w grupach, lecz ich sztuki są poza porównaniem. Jednostki bez wysyłki, w załadunku i z anulowanej wysyłki wchodzą do porównania.
- Gdy na jednostce brakuje klienta lub produktu, widok korzysta z jej zlecenia. Jeśli także na zleceniu brakuje produktu, ilość trafia do komunikatu o jednostkach bez przypisanego produktu.
