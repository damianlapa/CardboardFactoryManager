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

# contracts
urlpatterns += [
    path('contact-create/', ContractCreate.as_view(), name='contract-create')
]


# palettes
urlpatterns += [
    path('palette-quantities/', PaletteQuantitiesView.as_view(), name='palette-quantities'),
]

# reminders
urlpatterns += [
    path('reminders/', ReminderListView.as_view(), name='reminders'),
    path('reminder/<int:reminder_id>/', ReminderDetailsView.as_view(), name='reminder-details'),
    path('reminder-delete/<int:reminder_id>/', ReminderDeleteView.as_view(), name='reminder-delete')
]

# services
urlpatterns += [
    path('services/', ServiceListView.as_view(), name='services'),
    path('service/<int:pk>/', ServiceDetailView.as_view(), name='service-details'),
    path('service-create/', ServiceCreate.as_view(), name='service-create'),
    path('service-update/<int:pk>/', ServiceUpdate.as_view(), name='service-update'),
    path('service-delete/<int:pk>/', ServiceDelete.as_view(), name='service-delete'),
]

# profile
urlpatterns += [
    path('profile/', ProfileView.as_view(), name='profile')
]

# monthly card presence
urlpatterns += [
    path('mcp/<int:year>/<int:month>/<int:worker_id>/', MonthlyCardPresence.as_view(), name='mcp'),
    path('mcpa/<int:year>/<int:month>/', MonthlyCardPresenceAll.as_view(), name='mcpa')
]

# work reminders
urlpatterns += [
    path('workreminders/', WorkRemindersView.as_view(), name='workreminders'),
    path('workreminders/add/', WorkReminderAdd.as_view(), name='workreminders-add')
]

urlpatterns += [
    path('gluernumbers/', GluerNumberView.as_view(), name='gluernumbers'),
    path('gluernumberget/', GluerNumberGet.as_view()),
    path('polymernumberget/', PolymerNumberGet.as_view()),
    path('punchnumberget/', PunchNumberGet.as_view()),
]

# print polymers
urlpatterns += [
    path('print-polymers/', PrintPolymers.as_view(), name='print-polymers')
]

urlpatterns += [
    path('active_hours/', ActiveHours.as_view(), name='active-hours')
]

#to delete?
# urlpatterns += [
#     path('wwtest/', WorkersVacationsTest.as_view())
# ]

urlpatterns += [
    path('add-note/', NoteAdd.as_view(), name='add-note'),
    path('notes/', AllNotes.as_view(), name='notes'),
    path('note-details/<int:note_id>/', NoteDetailsView.as_view(), name='note-details'),
    path('note-delete/<int:note_id>/', NoteDeleteView.as_view(), name='note-delete'),
]
