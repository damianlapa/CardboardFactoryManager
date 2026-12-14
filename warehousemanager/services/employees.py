import datetime
from warehousemanager.models import WorkStationQualification
from production.models import WorkStation

from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from paker.access.employees import (
    can_edit_employee,
    can_view_absences,
    can_view_contracts,
    can_view_employee,
    can_view_employment_data,
    can_view_salary,
    can_view_vacations,
    can_view_work_time,
)

from paker.access.common import (
    is_boss,
    is_office_worker,
    is_production_worker,
    is_warehouse_worker
)

from warehousemanager.models import (
    Contract,
    Person,
)

from production.models import WorkStation
from warehousemanager.models import WorkStationQualification
from paker.access.employees import can_view_employee_list


def get_employee_list(*, include_inactive=False, user=None):
    today = datetime.date.today()

    if user and is_boss(user):

        employees = Person.objects.all()

        if not include_inactive:
            employees = employees.filter(
                job_end__isnull=True,
            )

        employees = employees.order_by(
            "last_name",
            "first_name",
        )
    else:
        employees = Person.objects.filter(user=user)

    rows = []

    for employee in employees:
        employment_end = (
            employee.job_end
            or today
        )

        if employee.job_start:
            employment_days = max(
                (employment_end - employee.job_start).days,
                0,
            )
        else:
            employment_days = 0

        years = employment_days // 365
        months = (
            employment_days % 365
        ) // 30

        if years:
            seniority_label = (
                f"{years} lat {months} mies."
            )
        else:
            seniority_label = (
                f"{months} mies."
            )

        medical_expired = (
            not employee.medical_examination
            or employee.medical_examination < today
        )

        rows.append({
            "employee": employee,
            "seniority_days": employment_days,
            "seniority_label": seniority_label,
            "is_active": employee.job_end is None,
            "medical_expired": medical_expired,
        })

    return rows


def get_employee_details(
    *,
    user,
    employee_id,
):
    employee = get_object_or_404(
        Person,
        id=employee_id,
    )

    if not can_view_employee(
        user,
        employee,
    ):
        raise PermissionDenied

    access = {
        "can_edit": can_edit_employee(user),

        "can_view_employment_data":
            can_view_employment_data(
                user,
                employee,
            ),

        "can_view_contracts":
            can_view_contracts(user),

        "can_view_salary":
            can_view_salary(user),

        "can_view_absences":
            can_view_absences(
                user,
                employee,
            ),

        "can_view_vacations":
            can_view_vacations(
                user,
                employee,
            ),

        "can_view_work_time":
            can_view_work_time(
                user,
                employee,
            ),
    }

    contracts = []

    if access["can_view_contracts"]:
        contracts = (
            Contract.objects
            .filter(worker=employee)
            .order_by("-date_start")
        )

    qualifications = (
        WorkStationQualification.objects
        .filter(person=employee)
        .select_related("workstation")
        .order_by("workstation")
    )

    available_workstations = WorkStation.objects.none()

    if access["can_edit"]:
        available_workstations = (
            WorkStation.objects
            .exclude(
                pk__in=qualifications.values_list(
                    "workstation_id",
                    flat=True,
                )
            )
        )

    return {
        "employee": employee,
        "contracts": contracts,
        "access": access,
        "qualifications": qualifications,
        "available_workstations": available_workstations,
        "today": datetime.datetime.today().date(),
    }


def get_employee_qualification_matrix(
    *,
    user,
    include_inactive=False,
    hidden_workstation_ids=None,
):
    if not can_view_employee_list(user):
        raise PermissionDenied

    hidden_ids = set()

    for value in hidden_workstation_ids or []:
        try:
            hidden_ids.add(int(value))
        except (TypeError, ValueError):
            continue

    # Zachowujemy istniejące zasady dostępu
    # do pracowników.
    if is_boss(user):
        employees = Person.objects.all()

        if not include_inactive:
            employees = employees.filter(
                job_end__isnull=True
            )
    else:
        employees = Person.objects.filter(
            user=user
        )

    employees = [
        employee
        for employee in employees
        if can_view_employee(user, employee)
    ]

    all_workstations = list(
        WorkStation.objects.all()
    )

    all_workstations.sort(
        key=lambda workstation: str(workstation).casefold()
    )

    visible_workstations = [
        workstation
        for workstation in all_workstations
        if workstation.pk not in hidden_ids
    ]

    qualifications = (
        WorkStationQualification.objects
        .filter(
            person_id__in=[
                employee.pk
                for employee in employees
            ],
            workstation_id__in=[
                workstation.pk
                for workstation in visible_workstations
            ],
        )
        .values(
            "person_id",
            "workstation_id",
            "acquired_at",
        )
    )

    qualification_map = {
        (
            qualification["person_id"],
            qualification["workstation_id"],
        ): qualification
        for qualification in qualifications
    }

    workstation_counts = {
        workstation.pk: 0
        for workstation in visible_workstations
    }

    rows = []
    workstation_count = len(visible_workstations)

    for employee in employees:
        cells = []
        qualification_count = 0

        for workstation in visible_workstations:
            qualification = qualification_map.get(
                (employee.pk, workstation.pk)
            )

            is_qualified = qualification is not None

            if is_qualified:
                qualification_count += 1
                workstation_counts[workstation.pk] += 1

            cells.append({
                "workstation_id": workstation.pk,
                "is_qualified": is_qualified,
                "acquired_at": (
                    qualification["acquired_at"]
                    if is_qualified
                    else None
                ),
            })

        coverage = (
            round(
                qualification_count
                / workstation_count * 100
            )
            if workstation_count
            else 0
        )

        rows.append({
            "employee": employee,
            "cells": cells,
            "qualification_count": qualification_count,
            "coverage": coverage,
            "is_active": employee.job_end is None,
        })

    # Najbardziej kompetentni pracownicy na górze.
    # Przy tej samej liczbie sortujemy alfabetycznie.
    rows.sort(
        key=lambda row: (
            -row["qualification_count"],
            row["employee"].last_name.casefold(),
            row["employee"].first_name.casefold(),
        )
    )

    columns = [
        {
            "workstation": workstation,
            "qualified_count": workstation_counts[
                workstation.pk
            ],
        }
        for workstation in visible_workstations
    ]

    workstation_options = [
        {
            "workstation": workstation,
            "is_visible": workstation.pk not in hidden_ids,
        }
        for workstation in all_workstations
    ]

    total_qualifications = sum(
        row["qualification_count"]
        for row in rows
    )

    total_possible = len(rows) * workstation_count

    matrix_coverage = (
        round(
            total_qualifications
            / total_possible * 100
        )
        if total_possible
        else 0
    )

    return {
        "rows": rows,
        "columns": columns,
        "workstation_options": workstation_options,

        "employee_count": len(rows),
        "workstation_count": workstation_count,
        "all_workstation_count": len(all_workstations),

        "hidden_workstation_count": (
            len(all_workstations) - workstation_count
        ),

        "total_qualifications": total_qualifications,
        "matrix_coverage": matrix_coverage,
        "include_inactive": include_inactive,
    }