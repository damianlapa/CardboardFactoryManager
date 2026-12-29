from django.contrib import admin
from django.urls import path, include
from warehousemanager.views import *

from paker.views.auth import (
    LoginView,
    LogoutView,
    RootView
)

from paker.views.dashboard import DashboardView


urlpatterns = [
    path('production/', include('production.urls')),
    path("quotations/", include("quotations.urls")),
    path("modern_production/", include("production.modern_urls")),
    path('orders/', include('orders.urls')),
    path('deliveries/', include('deliveries.urls')),
    path('tasks/', include('tasks.urls')),
    path('whm/', include('warehousemanager.urls')),
    path('warehouse/', include('warehouse.urls', namespace='warehouse')),
    path("modern_warehouse/", include("warehouse.modern_urls")),
    path("maintenance/", include("maintenance.urls")),
    path('admin/', admin.site.urls, name='admin'),
]

urlpatterns += [
    path(
        "login/",
        LoginView.as_view(),
        name="login",
    ),

    path(
        "logout/",
        LogoutView.as_view(),
        name="logout",
    ),

    path(
            "",
            RootView.as_view(),
            name="start-page",
    ),
]

urlpatterns += [
    path(
        "dashboard/",
        DashboardView.as_view(),
        name="dashboard",
    ),
]


# colors
urlpatterns += [
    path('colors/bucket/<int:bucket_id>/', BucketDetail.as_view(), name='bucket-details'),
    path('colors/bucket/<int:bucket_id>/qrcode/', BucketQRCode.as_view(), name='bucketQRcode')
]


# palettes
urlpatterns += [
    path('palette-quantities/', PaletteQuantitiesView.as_view(), name='palette-quantities'),
]

# services
urlpatterns += [
    path('services/', ServiceListView.as_view(), name='services'),
    path('service/<int:pk>/', ServiceDetailView.as_view(), name='service-details'),
    path('service-create/', ServiceCreate.as_view(), name='service-create'),
    path('service-update/<int:pk>/', ServiceUpdate.as_view(), name='service-update'),
    path('service-delete/<int:pk>/', ServiceDelete.as_view(), name='service-delete'),
]
# monthly card presence
urlpatterns += [
    path('mcp/<int:year>/<int:month>/<int:worker_id>/', MonthlyCardPresence.as_view(), name='mcp'),
    path('mcpa/<int:year>/<int:month>/', MonthlyCardPresenceAll.as_view(), name='mcpa')
]

urlpatterns += [
    path('gluernumberget/', GluerNumberGet.as_view()),
    path('polymernumberget/', PolymerNumberGet.as_view()),
    path('punchnumberget/', PunchNumberGet.as_view()),
]
