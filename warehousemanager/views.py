import datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import permission_required
from django.core.paginator import Paginator
from django.views.generic.edit import CreateView, UpdateView, DeleteView
from django.views.generic.detail import DetailView
from django.views.generic.list import ListView
from django.urls import reverse_lazy
import calendar
import json
import qrcode
from io import BytesIO
import base64
from PIL import Image, ImageDraw, ImageFont
from warehousemanager.functions import *
from warehousemanager.forms import *
from django.template.loader import get_template
from xhtml2pdf import pisa


class StartPage(View):
    def get(self, request):
        user = request.user
        visit_counter(user, 'index')
        if user.groups.filter(name="WarehouseWorker").exists():
            return redirect('warehouse:warehouse-list-view')
        return render(request, 'start-page.html', locals())

    def post(self, request):
        name = request.POST.get('login')
        password = request.POST.get('password')

        user = authenticate(username=name, password=password)

        if user is not None:
            login(request, user)

        return redirect('start-page')


class ServiceDetailView(PermissionRequiredMixin, DetailView):
    permission_required = 'warehousemanager.view_photopolymer_service'
    model = PhotopolymerService


class ServiceListView(PermissionRequiredMixin, ListView):
    permission_required = 'warehousemanager.view_photopolymer_service'
    model = PhotopolymerService


class ServiceCreate(PermissionRequiredMixin, CreateView):
    permission_required = 'warehousemanager.add_photopolymer_service'
    model = PhotopolymerService
    fields = ['photopolymer', 'send_date', 'company', 'service_description', 'return_date']


class ServiceUpdate(PermissionRequiredMixin, UpdateView):
    permission_required = 'warehousemanager.change_photopolymer_service'
    model = PhotopolymerService
    fields = ['photopolymer', 'send_date', 'company', 'service_description', 'return_date']
    template_name_suffix = '_update_form'


class ServiceDelete(PermissionRequiredMixin, DeleteView):
    permission_required = 'warehousemanager.delete_photopolymer_service'
    model = PhotopolymerService
    success_url = reverse_lazy('photopolymers')


class BucketDetail(View):
    def get(self, request, bucket_id):
        bucket = ColorBucket.objects.get(id=bucket_id)

        bucket_url = request.build_absolute_uri(reverse('bucket-details', args=[bucket_id]))

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )

        qr.add_data(bucket_url)
        qr.make(fit=True)

        # Generowanie obrazu QR
        img = qr.make_image(fill="black", back_color="white")

        # Konwersja do base64, aby można było osadzić w HTML
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        qr_code_base64 = base64.b64encode(buffer.getvalue()).decode()

        color = bucket.color
        color_hex = color.hex()

        today = datetime.date.today()

        data_str = bucket.usage

        history = data_str.split('/')
        data = []

        for h in history:
            data.append(h.split(';'))

        context = {
            'bucket': bucket,
            'qr_code': qr_code_base64,
            'color_hex': color_hex,
            'today': f'{today}',
            'start_value': bucket.weight,
            'data': data,
            'color': color
        }

        return render(request, 'warehousemanager-bucket-details.html', context)

    def post(self, request, bucket_id):
        bucket = ColorBucket.objects.get(id=bucket_id)
        date = request.POST.get("value0")
        value1 = request.POST.get("value1")
        value2 = request.POST.get("value2")

        # Aktualizacja historii użytkowania
        new_entry = f"{date};{value1};{value2}"
        bucket.usage = f"{bucket.usage}/{new_entry}" if bucket.usage else new_entry
        bucket.weight = value2
        bucket.save()

        return redirect('bucket-details', bucket_id=bucket.id)


class BucketQRCode(View):
    def get(self, request, bucket_id):
        bucket = get_object_or_404(ColorBucket, id=bucket_id)

        # Generowanie poprawnego URL do szczegółów wiadra
        bucket_url = request.build_absolute_uri(reverse('bucket-details', args=[bucket_id]))

        # Tworzymy kod QR z większym rozmiarem
        qr = qrcode.QRCode(
            version=1,  # Wersja większa (większa wersja - większy kod)
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=30,  # Zwiększenie rozmiaru pudełek
            border=4,
        )
        qr.add_data(bucket_url)
        qr.make(fit=True)

        qr_img = qr.make_image(fill="black", back_color="white")

        # Wymiary strony A4 w pikselach przy 300 DPI
        a4_width = 2480  # 210mm * 300 DPI
        a4_height = 3508  # 297mm * 300 DPI
        half_a4_height = a4_height // 2

        # Tworzymy nowy obrazek, na którym będą dwa zestawy kodu QR
        img = Image.new("RGB", (a4_width, half_a4_height * 2), "white")

        # Obliczanie pozycji wyśrodkowania QR
        qr_x = (a4_width - qr_img.width) // 2  # Pozycja X do wyśrodkowania
        qr_y = (half_a4_height - qr_img.height) // 2  # Pozycja Y do wyśrodkowania

        # Pierwszy obrazek QR - wyśrodkowany
        img.paste(qr_img, (qr_x, qr_y))

        # Dodanie kwadracika w kolorze wiadra obok kodu QR
        color_square_size = 500  # Rozmiar kwadracika
        color_square_position = (qr_x - color_square_size - 10, qr_y + 20)  # Pozycja kwadracika obok QR
        color_square_position2 = (qr_x - color_square_size - 10, qr_y + half_a4_height)

        color = bucket.color.hex()  # Zakładając, że color to np. #FF5733 lub 'red'
        color_square = Image.new("RGB", (color_square_size, color_square_size), color)
        img.paste(color_square, color_square_position)
        img.paste(color_square, color_square_position2)

        # Rysowanie tekstu pod pierwszym QR
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 60)  # Czcionka systemowa, rozmiar 40
        except IOError:
            font = ImageFont.load_default()

        # Więcej informacji o wiadrze
        text = f"ID: {bucket.id}\nKolor: {bucket.color}\n"
        text += (f"Dostawca: {bucket.provider}\nData produkcji: {bucket.production_date}\n"
                 f"Data ważności: {bucket.expiration_date}")

        # Rysowanie tekstu pod pierwszym kodem QR
        text_position = (10, qr_img.size[1] + 10)
        draw.text(text_position, text, fill="black", font=font)

        # Drugi obrazek QR poniżej pierwszego
        img.paste(qr_img, (qr_x, half_a4_height + qr_y))  # Drugi obrazek poniżej pierwszego

        # Rysowanie tekstu pod drugim QR
        text_position = (10, qr_img.size[1] + half_a4_height + 10)
        draw.text(text_position, text, fill="black", font=font)

        # Konwersja do pliku
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)

        # Zwracamy plik do pobrania
        response = HttpResponse(buffer.getvalue(), content_type="image/png")
        response["Content-Disposition"] = f'attachment; filename="bucket_{bucket_id}_qr_double.png"'
        return response


# contract view
class ContractCreate(PermissionRequiredMixin, CreateView):
    permission_required = 'warehousemanager.add_contract'
    model = Contract
    fields = ['worker', 'type', 'date_start', 'date_end', 'salary', 'extra_info']


# reminder view
class ReminderListView(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.view_reminder'

    def get(self, request):
        reminders = Reminder.objects.all().order_by('create_date')
        return render(request, 'warehousemanager-reminders-list.html', locals())


class ReminderDetailsView(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.view_reminder'

    def get(self, request, reminder_id):
        reminder = Reminder.objects.get(id=int(reminder_id))
        reminder_content = compose_mail(reminder)
        if not reminder.sent_date:
            reminder.sent_date = datetime.date.today()
            reminder.save()

        return render(request, 'warehousemanager-reminder-details.html', locals())


class ReminderDeleteView(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.delete_reminder'

    def get(self, request, reminder_id):
        reminder = Reminder.objects.get(id=int(reminder_id))
        reminder.delete()

        return redirect('reminders')


class PaletteQuantitiesView(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.view_palette'

    def get(self, request):
        providers = CardboardProvider.objects.all()
        provider = request.GET.get('provider')
        date_from = request.GET.get('date-from')
        date_to = request.GET.get('date-to')

        date_from_text = date_from if date_from else '2017-01-01'
        date_to_text = date_to if date_to else datetime.date.strftime(datetime.date.today(), '%Y-%m-%d')

        provider_object = CardboardProvider.objects.get(
            shortcut=provider) if provider else CardboardProvider.objects.get(shortcut='AQ')

        all_deliveries = []

        palettes = Palette.objects.all().order_by('type', 'width')

        palettes_list = []
        for p in palettes:
            palettes_list.append(p)

        deliveries_query = Delivery.objects.filter(provider=provider_object,
                                                   date_of_delivery__gte=datetime.datetime.strptime(date_from_text,
                                                                                                    '%Y-%m-%d'),
                                                   date_of_delivery__lte=datetime.datetime.strptime(date_to_text,
                                                                                                    '%Y-%m-%d'))

        for delivery in deliveries_query:
            result = [(delivery.date_of_delivery, delivery.id)] + ['-' for _ in palettes_list] + ['-' for _ in
                                                                                                  palettes_list]
            for p in PaletteQuantity.objects.filter(delivery=delivery):
                if p.status == 'DEL':
                    result[palettes_list.index(p.palette) + 1] = p.quantity
                else:
                    result[palettes_list.index(p.palette) + 1 + len(palettes)] = p.quantity
            all_deliveries.append(result)

        current_quantity_table_data = [['-' for _ in palettes_list], ['-' for _ in palettes_list],
                                       ['-' for _ in palettes_list]]
        for p in palettes_list:
            provider = provider if provider else 'AQ'

            palette_type = p.type
            palette_dimensions = f'{p.width}x{p.height}'

            del_palettes = PaletteQuantity.all_quantities_between_dates(provider=provider, palette_type=palette_type,
                                                                        palette_dimensions=palette_dimensions,
                                                                        date_from=date_from_text, date_to=date_to_text)
            ret_palettes = PaletteQuantity.all_quantities_between_dates(provider=provider, palette_type=palette_type,
                                                                        palette_dimensions=palette_dimensions,
                                                                        date_from=date_from_text, date_to=date_to_text,
                                                                        status='RET')
            difference = del_palettes - ret_palettes

            current_quantity_table_data[0][palettes_list.index(p)] = del_palettes
            current_quantity_table_data[1][palettes_list.index(p)] = ret_palettes
            current_quantity_table_data[2][palettes_list.index(p)] = difference

        return render(request, 'warehousemanager-palettes-quantities.html', locals())


# profile-view
class ProfileView(LoginRequiredMixin, View):
    login_url = reverse_lazy('login')

    def get(self, request):
        user = request.user
        form = PasswordForm()
        return render(request, 'warehousemanager-profile.html', locals())

    def post(self, request):

        form = PasswordForm(request.POST)
        user = request.user

        if form.is_valid():
            username = user.username

            if user.check_password(form.cleaned_data['old_password']) and form.cleaned_data['new_password'] == \
                    form.cleaned_data['repeated_password']:
                user.set_password(form.cleaned_data['new_password'])
                user.save()

                username = user.username

                user = authenticate(username=username, password=form.cleaned_data['new_password'])

                if user is not None:
                    login(request, user)

                statement = 'Password changed'

            else:

                statement = 'Password change unsuccessful'

            return render(request, 'warehousemanager-profile.html', locals())


class MonthlyCardPresence(PermissionRequiredMixin, View):
    permission_required = 'authentication_and_authorization.view_permission'
    login_url = reverse_lazy('login')

    def get(self, request, year, month, worker_id):

        def get_weekday_name(day_num):
            names = ('Pn', 'Wt', 'Śr', 'Cz', 'Pt', 'So', 'Nd')
            return names[day_num]

        def clear_some_data(some_list, list_of_indexes):
            for num in list_of_indexes:
                some_list[num] = ''

        worker = Person.objects.get(id=worker_id)
        date_from = datetime.datetime.strptime(f"{request.GET.get('from')} 00:00:00",
                                               '%Y-%m-%d %H:%M:%S') if request.GET.get('from') else None
        date_to = datetime.datetime.strptime(f"{request.GET.get('to')} 23:59:59",
                                             '%Y-%m-%d %H:%M:%S') if request.GET.get('to') else None

        now = datetime.datetime.now()

        summary = [0 for _ in range(19)]

        if month == 2:
            days = 28 if year % 4 != 0 else 29
        elif month in (4, 6, 9, 11):
            days = 30
        else:
            days = 31

        date_start = datetime.datetime.strptime(f'{year}-{month}-01', '%Y-%m-%d').date()
        date_end = datetime.datetime.strptime(f'{year}-{month}-{days}', '%Y-%m-%d').date()
        data = []

        days_data = [d for d in range(1, days + 1)]

        days_data_expanded = []

        for d in days_data:
            day = datetime.datetime.strptime(f'{year}-{month}-{d}', '%Y-%m-%d')
            day_info = []

            absence_type = None
            delay = None

            extra_hours = None
            extra_hours_value_h = None
            extra_hours_value_m = None
            extra_hours_sign = None

            vacation_day = None
            vacation_day_on_demand = None
            vacation_day_quarantine = None
            vacation_special = None
            vacation_free = None
            vacation_care = None
            vacation_illness = None
            vacation_other = None

            isolation = None
            unexcused_absence = None

            work_during_sunday_and_holidays = 0
            work_during_saturdays_and_free_days = 0
            extra_hours_value_to_add = 0

            try:
                holiday = Holiday.objects.get(holiday_date=day)
            except ObjectDoesNotExist:
                holiday = None

            try:
                absences = Absence.objects.get(worker=worker, absence_date=day)
            except ObjectDoesNotExist:
                absences = None

            try:
                extra_hours = ExtraHour.objects.get(worker=worker, extras_date=day)
            except ObjectDoesNotExist:
                extra_hours = None

            if absences:
                absence_type = absences.absence_type
                if absence_type == 'SP':
                    delay = absences.value
                elif absence_type == 'UW':
                    vacation_day = 1
                    summary[9] += 1
                elif absence_type == 'UŻ':
                    vacation_day_on_demand = 1
                    summary[10] += 1
                elif absence_type == 'KW':
                    vacation_day_quarantine = 1
                    summary[11] += 1
                elif absence_type == 'UO':
                    vacation_special = 1
                    summary[12] += 1
                elif absence_type == 'UB':
                    vacation_free = 1
                    summary[13] += 1
                elif absence_type == 'OP':
                    vacation_care = 1
                    summary[14] += 1
                elif absence_type == 'CH':
                    vacation_illness = 1
                    summary[15] += 1
                elif absence_type == 'IZ':
                    isolation = 1
                    summary[16] += 1
                elif absence_type == 'NN':
                    unexcused_absence = 1
                    summary[17] += 1
                elif absence_type == 'IN':
                    vacation_other = absences.additional_info
                    summary[18] += 1

            if extra_hours:
                extra_hours_value_h = int(extra_hours.quantity)
                extra_hours_value_m = int((extra_hours.quantity % 1) * 60)
                extra_hours_sign = True if extra_hours.full_day else False

                if day.isoweekday() == 7:
                    work_during_sunday_and_holidays += extra_hours.quantity
                    summary[4] += round(float(work_during_sunday_and_holidays), 2)
                    summary[5] += work_during_sunday_and_holidays
                elif day.isoweekday() == 6:
                    work_during_saturdays_and_free_days += extra_hours.quantity
                    summary[4] += round(float(work_during_saturdays_and_free_days), 2)
                    summary[6] += work_during_saturdays_and_free_days
                else:
                    extra_hours_value_to_add += extra_hours.quantity if extra_hours_sign else 0

            day_info.append(d)
            day_info.append(get_weekday_name(day.weekday()))
            # work start hour
            day_start = day + datetime.timedelta(hours=7)
            if delay:
                day_start += datetime.timedelta(minutes=delay)
            start_hour = f'{day_start.hour}' if day_start.hour >= 10 else f'0{day_start.hour}'
            start_minute = f'{day_start.minute}' if day_start.minute >= 10 else f'0{day_start.minute}'
            day_start_str = f'{start_hour}:{start_minute}'
            # day_info.append(day_start_str) if day.date() >= worker.job_start else day_info.append('')
            if day.date() >= worker.job_start:
                if worker.job_end:
                    if day.date() <= worker.job_end:
                        day_info.append(day_start_str)
                    else:
                        day_info.append('')
                else:
                    day_info.append(day_start_str)
            else:
                day_info.append('')

            # work end hour
            day_end = day + datetime.timedelta(hours=15)
            if extra_hours:
                if day_info[1] not in ('So', 'Nd'):
                    if extra_hours_sign:
                        day_end += datetime.timedelta(hours=extra_hours_value_h)
                        day_end += datetime.timedelta(minutes=extra_hours_value_m)
                    else:
                        day_end -= datetime.timedelta(hours=8 - extra_hours_value_h)
                        day_end -= datetime.timedelta(minutes=extra_hours_value_m)
                else:
                    day_end = day_start + datetime.timedelta(hours=extra_hours_value_h)
                    day_end += datetime.timedelta(minutes=extra_hours_value_m)

            end_hour = f'{day_end.hour}' if day_end.hour >= 10 else f'0{day_end.hour}'
            end_minute = f'{day_end.minute}' if day_end.minute >= 10 else f'0{day_end.minute}'
            day_end_str = f'{end_hour}:{end_minute}'
            # day_info.append(day_end_str) if day.date() >= worker.job_start else day_info.append('')
            if day.date() >= worker.job_start:
                if worker.job_end:
                    if day.date() <= worker.job_end:
                        day_info.append(day_end_str)
                    else:
                        day_info.append('')
                else:
                    day_info.append(day_end_str)
            else:
                day_info.append('')

            if day.date() >= worker.job_start:

                job_end = False

                if worker.job_end:
                    if day.date() > worker.job_end:
                        job_end = True

                if not job_end:
                    # hours at work
                    hours_at_work = f'{day_end - day_start}'
                    divided_time = hours_at_work.split(':')
                    hours_at_work = round(float(divided_time[0]) + float(divided_time[1]) / 60, 2)
                    day_info.append(hours_at_work)
                    if not holiday:
                        if day_info[1] not in ('So', 'Nd'):
                            if not absences:
                                summary[4] += hours_at_work
                            else:
                                if absence_type == 'SP' or absence_type == 'D':
                                    summary[4] += hours_at_work
                else:
                    day_info.append('')

            else:
                day_info.append('')

            # sundays and holidays
            day_info.append('') if not work_during_sunday_and_holidays else day_info.append(
                work_during_sunday_and_holidays)

            # extra free days
            day_info.append('') if not work_during_saturdays_and_free_days else day_info.append(
                work_during_saturdays_and_free_days)

            # night time work
            day_info.append('')

            # extra_time_work
            day_info.append('') if not extra_hours_value_to_add else day_info.append(extra_hours_value_to_add)
            summary[8] += extra_hours_value_to_add

            # vacation_day
            day_info.append(vacation_day) if vacation_day else day_info.append('')
            if vacation_day:
                clear_some_data(day_info, [2, 3, 4])

            # vacation_day_on_demand
            day_info.append(vacation_day_on_demand) if vacation_day_on_demand else day_info.append('')
            if vacation_day_on_demand:
                clear_some_data(day_info, [2, 3, 4])

            # vacation quarantine
            day_info.append(vacation_day_quarantine) if vacation_day_quarantine else day_info.append('')
            if vacation_day_quarantine:
                clear_some_data(day_info, [2, 3, 4])

            # vacation special
            day_info.append(vacation_special) if vacation_special else day_info.append('')
            if vacation_special:
                clear_some_data(day_info, [2, 3, 4])

            # free vacation
            day_info.append(vacation_free) if vacation_free else day_info.append('')
            if vacation_free:
                clear_some_data(day_info, [2, 3, 4])

            # home care
            day_info.append(vacation_care) if vacation_care else day_info.append('')
            if vacation_care:
                clear_some_data(day_info, [2, 3, 4])

            # illness
            day_info.append(vacation_illness) if vacation_illness else day_info.append('')
            if vacation_illness:
                clear_some_data(day_info, [2, 3, 4])

            # isolation
            day_info.append(isolation) if isolation else day_info.append('')
            if isolation:
                clear_some_data(day_info, [2, 3, 4])

            # unexcused absence
            day_info.append(unexcused_absence) if unexcused_absence else day_info.append('')
            if unexcused_absence:
                clear_some_data(day_info, [2, 3, 4])

            # other
            day_info.append(vacation_other) if vacation_other else day_info.append('')
            if vacation_other:
                clear_some_data(day_info, [2, 3, 4])

            # any absence
            day_info.append('white')
            if any((vacation_day, vacation_special, vacation_free, vacation_care, vacation_illness, vacation_other,
                    vacation_day_quarantine, unexcused_absence, isolation, vacation_day_on_demand)):
                clear_some_data(day_info, [2, 3, 4])
                day_info[19] = '#E9967A'

            if day_info[1] in ('So', 'Nd') or holiday:
                if not extra_hours:
                    clear_some_data(day_info, [2, 3, 4])
                else:
                    pass
                if any((vacation_day, vacation_special, vacation_free, vacation_care, vacation_illness, vacation_other,
                        vacation_day_quarantine, unexcused_absence, isolation, vacation_day_on_demand)):
                    clear_some_data(day_info, [2, 3, 4])
                    day_info[19] = '#E9967A'
                else:
                    day_info[19] = '#FFEB97'

            days_data_expanded.append(day_info)

        summary[4] = round(summary[4], 2)

        logo_url = os.environ['PAKER_MAIN'] + 'static/images/paker-logo.png'
        font_url = os.environ['PAKER_MAIN'] + 'static/fonts/roboto/'

        template_path = 'whm/worker-timetable.html'
        context = locals()
        # Create a Django response object, and specify content_type as pdf
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'filename="report.pdf"'
        # find the template and render it.
        template = get_template(template_path)
        html = template.render(context)

        # create a pdf
        pisa_status = pisa.CreatePDF(
            html, dest=response, encoding='UTF-8')
        # if error
        if pisa_status.err:
            return HttpResponse('We had some errors <pre>' + html + '</pre>')
        return response


class MonthlyCardPresenceAll(PermissionRequiredMixin, View):
    permission_required = 'authentication_and_authorization.view_permission'
    login_url = reverse_lazy('login')

    def get(self, request, year, month):

        def get_weekday_name(day_num):
            names = ('Pn', 'Wt', 'Śr', 'Cz', 'Pt', 'So', 'Nd')
            return names[day_num]

        def clear_some_data(some_list, list_of_indexes):
            for num in list_of_indexes:
                some_list[num] = ''

        workers = Person.active_workers_at_month(int(year), int(month))

        if request.GET.get('uop') == 'yes':
            contracts = Contract.contracts_during_the_month(month, year, 'UOP')
            workers = []
            for c in contracts:
                if c.worker not in workers:
                    workers.append(c.worker)
        if request.GET.get('uz') == 'yes':
            contracts = Contract.contracts_during_the_month(month, year, 'UZ')
            workers = []
            for c in contracts:
                if c.worker not in workers:
                    workers.append(c.worker)
        if request.GET.get('fz') == 'yes':
            contracts = Contract.contracts_during_the_month(month, year, 'FZ')
            workers = []
            for c in contracts:
                if c.worker not in workers:
                    workers.append(c.worker)

        # Create a Django response object, and specify content_type as pdf
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'filename="{year}-{month} timetable.pdf"'
        logo_url = os.environ['PAKER_MAIN'] + 'static/images/paker-logo.png'
        font_url = os.environ['PAKER_MAIN'] + 'static/fonts/roboto/'

        html = None

        date_from = datetime.datetime.strptime(f"{request.GET.get('from')} 00:00:00",
                                               '%Y-%m-%d %H:%M:%S') if request.GET.get('from') else None
        date_to = datetime.datetime.strptime(f"{request.GET.get('to')} 23:59:59",
                                             '%Y-%m-%d %H:%M:%S') if request.GET.get('to') else None

        now = datetime.datetime.now()

        month = int(month)

        if month == 2:
            days = 28 if year % 4 != 0 else 29
        elif month in (4, 6, 9, 11):
            days = 30
        else:
            days = 31

        date_start = datetime.datetime.strptime(f'{year}-{month}-01', '%Y-%m-%d').date()
        date_end = datetime.datetime.strptime(f'{year}-{month}-{days}', '%Y-%m-%d').date()

        for worker in workers:
            summary = [0 for _ in range(19)]

            summary = [0 for _ in range(19)]

            data = []

            days_data = [d for d in range(1, days + 1)]

            days_data_expanded = []

            for d in days_data:
                day = datetime.datetime.strptime(f'{year}-{month}-{d}', '%Y-%m-%d')
                day_info = []

                absence_type = None
                delay = None

                extra_hours = None
                extra_hours_value_h = None
                extra_hours_value_m = None
                extra_hours_sign = None

                vacation_day = None
                vacation_day_on_demand = None
                vacation_day_quarantine = None
                vacation_special = None
                vacation_free = None
                vacation_care = None
                vacation_illness = None
                vacation_other = None

                isolation = None
                unexcused_absence = None

                work_during_sunday_and_holidays = 0
                work_during_saturdays_and_free_days = 0
                extra_hours_value_to_add = 0

                try:
                    holiday = Holiday.objects.get(holiday_date=day)
                except ObjectDoesNotExist:
                    holiday = None

                try:
                    absences = Absence.objects.get(worker=worker, absence_date=day)
                except ObjectDoesNotExist:
                    absences = None

                try:
                    extra_hours = ExtraHour.objects.get(worker=worker, extras_date=day)
                except ObjectDoesNotExist:
                    extra_hours = None

                if absences:
                    absence_type = absences.absence_type
                    if absence_type == 'SP':
                        delay = absences.value
                    elif absence_type == 'UW':
                        vacation_day = 1
                        summary[9] += 1
                    elif absence_type == 'UŻ':
                        vacation_day_on_demand = 1
                        summary[10] += 1
                    elif absence_type == 'KW':
                        vacation_day_quarantine = 1
                        summary[11] += 1
                    elif absence_type == 'UO':
                        vacation_special = 1
                        summary[12] += 1
                    elif absence_type == 'UB':
                        vacation_free = 1
                        summary[13] += 1
                    elif absence_type == 'OP':
                        vacation_care = 1
                        summary[14] += 1
                    elif absence_type == 'CH':
                        vacation_illness = 1
                        summary[15] += 1
                    elif absence_type == 'IZ':
                        isolation = 1
                        summary[16] += 1
                    elif absence_type == 'NN':
                        unexcused_absence = 1
                        summary[17] += 1
                    elif absence_type == 'IN':
                        vacation_other = absences.additional_info
                        summary[18] += 1

                if extra_hours:
                    extra_hours_value_h = int(extra_hours.quantity)
                    extra_hours_value_m = int((extra_hours.quantity % 1) * 60)
                    extra_hours_sign = True if extra_hours.full_day else False

                    if day.isoweekday() == 7:
                        work_during_sunday_and_holidays += extra_hours.quantity
                        summary[4] += round(float(work_during_sunday_and_holidays), 2)
                        summary[5] += work_during_sunday_and_holidays
                    elif day.isoweekday() == 6:
                        work_during_saturdays_and_free_days += extra_hours.quantity
                        summary[4] += round(float(work_during_saturdays_and_free_days), 2)
                        summary[6] += work_during_saturdays_and_free_days
                    else:
                        extra_hours_value_to_add += extra_hours.quantity if extra_hours_sign else 0

                day_info.append(d)
                day_info.append(get_weekday_name(day.weekday()))
                # work start hour
                day_start = day + datetime.timedelta(hours=7)
                if delay:
                    day_start += datetime.timedelta(minutes=delay)
                start_hour = f'{day_start.hour}' if day_start.hour >= 10 else f'0{day_start.hour}'
                start_minute = f'{day_start.minute}' if day_start.minute >= 10 else f'0{day_start.minute}'
                day_start_str = f'{start_hour}:{start_minute}'
                # day_info.append(day_start_str) if day.date() >= worker.job_start else day_info.append('')
                if day.date() >= worker.job_start:
                    if worker.job_end:
                        if day.date() <= worker.job_end:
                            day_info.append(day_start_str)
                        else:
                            day_info.append('')
                    else:
                        day_info.append(day_start_str)
                else:
                    day_info.append('')

                # work end hour
                day_end = day + datetime.timedelta(hours=15)
                if extra_hours:
                    print(extra_hours_value_h, extra_hours_value_m)
                    if day_info[1] not in ('So', 'Nd'):
                        if extra_hours_sign:
                            day_end += datetime.timedelta(hours=extra_hours_value_h)
                            day_end += datetime.timedelta(minutes=extra_hours_value_m)
                        else:
                            day_end -= datetime.timedelta(hours=8 - extra_hours_value_h)
                            day_end += datetime.timedelta(minutes=extra_hours_value_m)
                    else:
                        day_end = day_start + datetime.timedelta(hours=extra_hours_value_h)
                        day_end += datetime.timedelta(minutes=extra_hours_value_m)

                end_hour = f'{day_end.hour}' if day_end.hour >= 10 else f'0{day_end.hour}'
                end_minute = f'{day_end.minute}' if day_end.minute >= 10 else f'0{day_end.minute}'
                day_end_str = f'{end_hour}:{end_minute}'
                # day_info.append(day_end_str) if day.date() >= worker.job_start else day_info.append('')
                if day.date() >= worker.job_start:
                    if worker.job_end:
                        if day.date() <= worker.job_end:
                            day_info.append(day_end_str)
                        else:
                            day_info.append('')
                    else:
                        day_info.append(day_end_str)
                else:
                    day_info.append('')

                if day.date() >= worker.job_start:

                    job_end = False

                    if worker.job_end:
                        if day.date() > worker.job_end:
                            job_end = True

                    if not job_end:
                        # hours at work
                        hours_at_work = f'{day_end - day_start}'
                        divided_time = hours_at_work.split(':')
                        hours_at_work = round(float(divided_time[0]) + float(divided_time[1]) / 60, 2)
                        day_info.append(hours_at_work)
                        if not holiday:
                            if day_info[1] not in ('So', 'Nd'):
                                if not absences:
                                    summary[4] += hours_at_work
                                else:
                                    if absence_type == 'SP' or absence_type == 'D':
                                        summary[4] += hours_at_work
                    else:
                        day_info.append('')

                else:
                    day_info.append('')

                # sundays and holidays
                day_info.append('') if not work_during_sunday_and_holidays else day_info.append(
                    work_during_sunday_and_holidays)

                # extra free days
                day_info.append('') if not work_during_saturdays_and_free_days else day_info.append(
                    work_during_saturdays_and_free_days)

                # night time work
                day_info.append('')

                # extra_time_work
                day_info.append('') if not extra_hours_value_to_add else day_info.append(extra_hours_value_to_add)
                summary[8] += extra_hours_value_to_add

                # vacation_day
                day_info.append(vacation_day) if vacation_day else day_info.append('')
                if vacation_day:
                    clear_some_data(day_info, [2, 3, 4])

                # vacation_day_on_demand
                day_info.append(vacation_day_on_demand) if vacation_day_on_demand else day_info.append('')
                if vacation_day_on_demand:
                    clear_some_data(day_info, [2, 3, 4])

                # vacation quarantine
                day_info.append(vacation_day_quarantine) if vacation_day_quarantine else day_info.append('')
                if vacation_day_quarantine:
                    clear_some_data(day_info, [2, 3, 4])

                # vacation special
                day_info.append(vacation_special) if vacation_special else day_info.append('')
                if vacation_special:
                    clear_some_data(day_info, [2, 3, 4])

                # free vacation
                day_info.append(vacation_free) if vacation_free else day_info.append('')
                if vacation_free:
                    clear_some_data(day_info, [2, 3, 4])

                # home care
                day_info.append(vacation_care) if vacation_care else day_info.append('')
                if vacation_care:
                    clear_some_data(day_info, [2, 3, 4])

                # illness
                day_info.append(vacation_illness) if vacation_illness else day_info.append('')
                if vacation_illness:
                    clear_some_data(day_info, [2, 3, 4])

                # isolation
                day_info.append(isolation) if isolation else day_info.append('')
                if isolation:
                    clear_some_data(day_info, [2, 3, 4])

                # unexcused absence
                day_info.append(unexcused_absence) if unexcused_absence else day_info.append('')
                if unexcused_absence:
                    clear_some_data(day_info, [2, 3, 4])

                # other
                day_info.append(vacation_other) if vacation_other else day_info.append('')
                if vacation_other:
                    clear_some_data(day_info, [2, 3, 4])

                # any absence
                day_info.append('white')
                if any((vacation_day, vacation_special, vacation_free, vacation_care, vacation_illness, vacation_other,
                        vacation_day_quarantine, unexcused_absence, isolation, vacation_day_on_demand)):
                    clear_some_data(day_info, [2, 3, 4])
                    day_info[19] = '#E9967A'

                if day_info[1] in ('So', 'Nd') or holiday:
                    if not extra_hours:
                        clear_some_data(day_info, [2, 3, 4])
                    else:
                        pass
                    if any((vacation_day, vacation_special, vacation_free, vacation_care, vacation_illness,
                            vacation_other,
                            vacation_day_quarantine, unexcused_absence, isolation, vacation_day_on_demand)):
                        clear_some_data(day_info, [2, 3, 4])
                        day_info[19] = '#E9967A'
                    else:
                        day_info[19] = '#FFEB97'

                days_data_expanded.append(day_info)

            summary[4] = round(summary[4], 2)

            template_path = 'whm/workers-timetable.html'
            context = locals()
            # find the template and render it.
            template = get_template(template_path)
            if not html:
                html = template.render(context)
            else:
                html = html + template.render(context)

        # create a pdf
        pisa_status = pisa.CreatePDF(
            html, dest=response, encoding='UTF-8')
        # if error
        if pisa_status.err:
            return HttpResponse('We had some errors <pre>' + html + '</pre>')
        return response


class WorkRemindersView(PermissionRequiredMixin, View):
    permission_required = 'authentication_and_authorization.view_permission'
    login_url = reverse_lazy('login')

    def get(self, request):
        if request.GET.get('all') == '+':
            reminders = WorkReminder.objects.all()
        else:
            reminders = WorkReminder.objects.filter(active=True)

        return render(request, 'whm/workreminders.html', locals())


class WorkReminderAdd(PermissionRequiredMixin, View):
    permission_required = 'authentication_and_authorization.view_permission'
    login_url = reverse_lazy('login')

    def get(self, request):
        form = WorkReminderForm()
        return render(request, 'whm/workreminder-add.html', locals())

    def post(self, request):
        form = WorkReminderForm(request.POST)

        if form.is_valid():
            new_reminder = WorkReminder(**form.cleaned_data)
            new_reminder.save()
            return redirect('workreminders')

        else:
            pass


class GluerNumberView(PermissionRequiredMixin, View):
    permission_required = "warehouse.view_gluer_number"
    login_url = reverse_lazy('login')

    def get(self, request):
        gluer_numbers = GluerNumber.objects.all().order_by('number')
        return render(request, 'whm/gluernumbers.html', locals())


class GluerNumberGet(View):
    def get(self, request):
        dimensions = request.GET.get('dimensions')
        customer = request.GET.get('customer')
        try:
            gluer_number = GluerNumber.objects.get(dimensions=dimensions, customer=Buyer.objects.get(name=customer))
            data = {
                'number': gluer_number.number,
                'comments': gluer_number.comments
            }
            return JsonResponse(data)
        except Exception as e:
            pass


class PolymerNumberGet(View):
    def get(self, request):
        name = request.GET.get('name')
        dimensions = request.GET.get('dimensions')
        customer = request.GET.get('customer')
        try:
            if customer:
                try:
                    customer = Buyer.objects.get(name=customer)
                except Exception:
                    customer = None
            if name and dimensions and customer:
                polymers = Photopolymer.objects.filter(name=name, dimensions=dimensions, customer=customer)
            elif name and dimensions:
                polymers = Photopolymer.objects.filter(name=name, dimensions=dimensions)
            elif name and customer:
                polymers = Photopolymer.objects.filter(name=name, customer=customer)
            elif customer and dimensions:
                polymers = Photopolymer.objects.filter(dimensions=dimensions, customer=customer)
            elif name:
                polymers = Photopolymer.objects.filter(name=name)
            elif dimensions:
                polymers = Photopolymer.objects.filter(dimensions=dimensions)
            elif customer:
                polymers = Photopolymer.objects.filter(customer=customer)
            else:
                polymers = None
            if polymers:
                colors = ''
                numbers = ''
                for p in polymers:
                    letter = '' if not p.identification_letter else p.identification_letter
                    numbers += f'{p.identification_number}{letter}' + ', '
                    for c in p.colors.all():
                        colors += c.number + ', '
                numbers = numbers[:-2]
                colors = colors[:-2]
                data = {
                    'number': numbers,
                    'colors': colors
                }
                data = {
                    'number': numbers,
                    'colors': colors
                }
            else:
                data = {}
            return JsonResponse(data)
        except Exception as e:
            pass


class PunchNumberGet(View):
    def get(self, request):
        name = request.GET.get('name')
        dimensions = request.GET.get('dimensions')

        punches = Punch.objects.filter(name=name)
        punch_data = None

        if punches:
            punch = punches[0]
            punch_data = str(punch.type) + '||'
            if punch.type_letter:
                punch_data += punch.type_letter
            if punch.type_num:
                if float(punch.type_num) % int(punch.type_num) != 0:
                    punch_data += str(punch.type_num)
                else:
                    punch_data += str(int(punch.type_num))

        data = {
            'dimensions': dimensions,
            'name': name,
            'count': len(punches),
            'punch': punch_data
        }
        return JsonResponse(data)


class PrintPolymers(LoginRequiredMixin, View):
    login_url = reverse_lazy('login')

    def get(self, request):
        polymers = Photopolymer.objects.filter(active=True)

        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'filename="polymers.pdf"'
        logo_url = os.environ['PAKER_MAIN'] + 'static/images/paker-logo.png'
        font_url = os.environ['PAKER_MAIN'] + 'static/fonts/roboto/'

        html = None

        now = datetime.datetime.now()

        template_path = 'whm/polymers-all-list.html'
        context = locals()
        template = get_template(template_path)
        if not html:
            html = template.render(context)
        else:
            html = html + template.render(context)

        # create a pdf
        pisa_status = pisa.CreatePDF(
            html, dest=response, encoding='UTF-8')
        # if error
        if pisa_status.err:
            return HttpResponse('We had some errors <pre>' + html + '</pre>')
        return response


class ActiveHours(LoginRequiredMixin, View):
    login_url = reverse_lazy('login')

    def get(self, request):
        d = request.GET.get('d')
        m = request.GET.get('m')
        y = request.GET.get('y')

        first_day = datetime.date(2024, 1, 1)
        if all((y, m, d)):
            d = int(d)
            m = int(m)
            y = int(y)
            first_day = datetime.date(y, m, d)
        day = first_day
        last_day = datetime.date.today() + datetime.timedelta(days=1)

        ld = request.GET.get('ld')
        lm = request.GET.get('lm')
        ly = request.GET.get('ly')

        if all((ly, lm, ld)):
            ld = int(ld)
            lm = int(lm)
            ly = int(ly)
            last_day = datetime.date(ly, lm, ld)

        weeks = []
        months = []
        week = []
        month = []
        months_results = []
        weeks_results = []

        while day != last_day:
            holiday = Holiday.objects.filter(holiday_date=day)
            if not holiday:
                day_data = Person.active_hours_per_day(day)
                if day.isoweekday() <= 5:
                    week.append(day_data)

                else:
                    if week:
                        weeks.append(week)
                        week = []
                if calendar.monthrange(day.year, day.month)[1] != day.day:
                    if day.isoweekday() <= 5:
                        month.append(day_data)
                else:
                    months.append([f'{day.year}.{day.month}'] + [month])
                    month = []
            day += datetime.timedelta(days=1)

        for m in months:
            result = [0 for _ in range(6)]
            for day in m[1]:
                result = [x + y for x, y in zip(result, day)]
            result.append(sum(result))
            result = list(map(int, result))
            months_results.append([m[0]] + result)

        for w in weeks:
            result = [0 for _ in range(6)]
            for day in w:
                result = [x + y for x, y in zip(result, day)]
            result.append(sum(result))
            weeks_results.append(result)

        return render(request, 'whm/active_hours.html', locals())


# to delete?
# class WorkersVacationsTest(View):
#     def get(self, request):
#         result = ''
#         workers = Person.objects.all()
#         workers_cumulative = {}
#         for y in range(2017, datetime.date.today().year + 1):
#             result += f'<h1>{y}</h1>'
#             for w in workers:
#                 if w.worker_vacation_in_year(y):
#                     if not w.job_end:
#                         vacations = 0 if not 'UW' in w.worker_vacations(y).keys() else w.worker_vacations(y)['UW']
#                         vacations_on_demand = 0 if not 'UŻ' in w.worker_vacations(y).keys() else w.worker_vacations(y)['UŻ']
#                         vacations += vacations_on_demand
#                         result += f'<h3>{w} - [{w.worker_vacation_in_year(y) - vacations}] {w.worker_vacation_in_year(y)} - {w.worker_vacations(y)}</h3>'
#                         if w in workers_cumulative.keys():
#                             workers_cumulative[w] += w.worker_vacation_in_year(y) - vacations
#                         else:
#                             workers_cumulative[w] = w.worker_vacation_in_year(y) - vacations
#             result += '<hr>'
#
#         result += '<hr>'
#         workers_data = [(worker, workers_cumulative[worker]) for worker in workers_cumulative.keys()]
#         workers_data.sort(key=lambda x:x[0].last_name)
#
#         for data in workers_data:
#             result += f'<h2>{data[0]} :: {data[1]}<h2>'
#
#
#         return HttpResponse(result)


class NoteAdd(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.add_note'

    def get(self, request):
        note_form = NoteForm()

        return render(request, 'warehousemanager-add-note.html', locals())

    def post(self, request):
        note_form = NoteForm(request.POST)
        if note_form.is_valid():
            genre = note_form.cleaned_data['genre']
            title = note_form.cleaned_data['title']
            content = note_form.cleaned_data['content']
            new_note = Note.objects.create(genre=genre, title=title, content=content)

            new_note.save()

            return redirect('deliveries-calendar')


# wszystkie notatki
class AllNotes(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.view_note'

    def get(self, request):
        all_notes = Note.objects.all()
        return render(request, 'warehousemanager-all-notes.html', locals())


class NoteDetailsView(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.view_note'

    def get(self, request, note_id):
        note = Note.objects.get(id=note_id)
        return render(request, 'note-details.html', locals())


class NoteDeleteView(PermissionRequiredMixin, View):
    permission_required = 'warehousemanager.view_note'

    def get(self, request, note_id):
        note = Note.objects.get(id=note_id)
        note.delete()
        return redirect('deliveries-calendar')


from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views import View

from warehousemanager.forms import PersonPinForm
from warehousemanager.models import Person


class PersonPinChangeView(LoginRequiredMixin, View):
    login_url = "login"
    template_name = "whm/person_pin_change.html"

    def get_person(self, request):
        return Person.objects.filter(
            user=request.user,
            # job_end__isnull=True,
        ).first()

    def get(self, request):

        print('%%%%')
        person = self.get_person(request)

        if not person:
            messages.error(
                request,
                "Zalogowany użytkownik nie ma przypisanego aktywnego pracownika.",
            )
            return redirect("/")

        form = PersonPinForm()

        return render(request, self.template_name, {
            "form": form,
            "person": person,
            "has_pin": person.has_pin(),
        })

    def post(self, request):
        person = self.get_person(request)

        if not person:
            messages.error(
                request,
                "Zalogowany użytkownik nie ma przypisanego aktywnego pracownika.",
            )
            return redirect("/")

        form = PersonPinForm(request.POST)
        has_pin = person.has_pin()

        if form.is_valid():
            current_pin = (
                form.cleaned_data.get("current_pin") or ""
            ).strip()

            new_pin = form.cleaned_data["new_pin"]

            # Zmiana istniejącego PIN-u wymaga obecnego PIN-u
            if has_pin:
                if not current_pin:
                    form.add_error(
                        "current_pin",
                        "Podaj obecny PIN.",
                    )

                elif not person.check_pin(current_pin):
                    form.add_error(
                        "current_pin",
                        "Obecny PIN jest nieprawidłowy.",
                    )

                elif current_pin == new_pin:
                    form.add_error(
                        "new_pin",
                        "Nowy PIN musi być inny niż obecny.",
                    )

            if not form.errors:
                person.set_pin(new_pin)
                person.save(update_fields=["pin"])

                messages.success(
                    request,
                    "PIN został ustawiony." if not has_pin
                    else "PIN został zmieniony.",
                )

                return redirect("person-pin-change")

        return render(request, self.template_name, {
            "form": form,
            "person": person,
            "has_pin": has_pin,
        })