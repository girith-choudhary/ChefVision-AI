from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.timesheet.models import (
    AnnouncementAcknowledgment,
    Employee,
    EmployeeSchedule,
    Restaurant,
    RestaurantTiming,
    Shift,
    TeamAnnouncement,
)

DEFAULT_RESTAURANT_NAME = "TacoExpress"
SLOT_MINUTES = 15
SCHEDULE_DAYS = 7
ANNOUNCEMENT_PRIORITIES = {"low", "normal", "high", "urgent"}


def _end_time(start: time, minutes: int) -> tuple[time, bool]:
    started = datetime.combine(date.today(), start)
    ended = started + timedelta(minutes=minutes)
    return ended.time(), ended.date() != date.today()


def _is_available(start: time, open_time: time, close_time: time) -> bool:
    if close_time <= open_time:
        return start >= open_time or start < close_time
    return open_time <= start < close_time


async def get_or_create_default_restaurant(session: AsyncSession) -> Restaurant:
    restaurants = (
        await session.scalars(select(Restaurant).order_by(Restaurant.id))
    ).all()
    if restaurants:
        return restaurants[0]

    restaurant = await session.scalar(
        select(Restaurant).where(Restaurant.name == DEFAULT_RESTAURANT_NAME)
    )
    if restaurant:
        return restaurant

    restaurant = Restaurant(name=DEFAULT_RESTAURANT_NAME)
    session.add(restaurant)
    await session.commit()
    await session.refresh(restaurant)
    return restaurant


async def get_timesheet_setup(session: AsyncSession) -> dict:
    restaurant = await get_or_create_default_restaurant(session)
    first_timing = await session.scalar(
        select(RestaurantTiming)
        .where(RestaurantTiming.restaurant_id == restaurant.id)
        .order_by(RestaurantTiming.timing_date)
        .limit(1)
    )
    shift_count = len(
        (await session.scalars(select(Shift).where(Shift.restaurant_id == restaurant.id))).all()
    )

    return {
        "configured": first_timing is not None and shift_count > 0,
        "restaurant": {"id": restaurant.id, "name": restaurant.name},
        "default_open_time": first_timing.open_time.isoformat() if first_timing else None,
        "default_close_time": first_timing.close_time.isoformat() if first_timing else None,
    }


async def create_timesheet_setup(
    session: AsyncSession,
    open_time: time,
    close_time: time,
    start_date: date | None = None,
) -> dict:
    restaurant = await get_or_create_default_restaurant(session)
    today = date.today()
    setup_start = start_date or today - timedelta(days=today.weekday())
    dates = [setup_start + timedelta(days=offset) for offset in range(SCHEDULE_DAYS)]

    existing_timings = await session.scalars(
        select(RestaurantTiming).where(
            RestaurantTiming.restaurant_id == restaurant.id,
            RestaurantTiming.timing_date.in_(dates),
        )
    )
    existing_shifts = await session.scalars(
        select(Shift).where(
            Shift.restaurant_id == restaurant.id,
            Shift.shift_date.in_(dates),
        )
    )
    if existing_timings.first() or existing_shifts.first():
        raise ValueError("Schedule setup already exists")

    for timing_date in dates:
        session.add(RestaurantTiming(
            restaurant_id=restaurant.id,
            timing_date=timing_date,
            open_time=open_time,
            close_time=close_time,
            available=True,
        ))
        current = datetime.combine(timing_date, time.min)
        day_end = current + timedelta(days=1)

        while current < day_end:
            start_time = current.time()
            end_time, ends_next_day = _end_time(start_time, SLOT_MINUTES)
            available = _is_available(start_time, open_time, close_time)
            session.add(Shift(
                restaurant_id=restaurant.id,
                shift_date=timing_date,
                start_time=start_time,
                end_time=end_time,
                ends_next_day=ends_next_day,
                label="Available" if available else "Unavailable",
                status="available" if available else "unavailable",
            ))
            current += timedelta(minutes=SLOT_MINUTES)

    await session.commit()
    return await get_timesheet_schedule(session, setup_start)


async def get_timesheet_schedule(session: AsyncSession, start_date: date | None = None) -> dict:
    restaurant = await get_or_create_default_restaurant(session)
    today = date.today()
    schedule_start = start_date or today - timedelta(days=today.weekday())
    schedule_end = schedule_start + timedelta(days=SCHEDULE_DAYS)
    timings = await session.scalars(
        select(RestaurantTiming)
        .where(
            RestaurantTiming.restaurant_id == restaurant.id,
            RestaurantTiming.timing_date >= schedule_start,
            RestaurantTiming.timing_date < schedule_end,
        )
        .order_by(RestaurantTiming.timing_date)
    )
    shifts = (await session.scalars(
        select(Shift)
        .where(
            Shift.restaurant_id == restaurant.id,
            Shift.shift_date >= schedule_start,
            Shift.shift_date < schedule_end,
        )
        .order_by(Shift.shift_date, Shift.start_time)
    )).all()
    shift_ids = {shift.id for shift in shifts}
    assignments: dict[int, tuple[EmployeeSchedule, Employee]] = {}
    employees = (await session.scalars(
        select(Employee)
        .where(Employee.restaurant_id == restaurant.id, Employee.active.is_(True))
        .order_by(Employee.name)
    )).all()
    if shift_ids:
        rows = await session.execute(
            select(EmployeeSchedule, Employee)
            .join(Employee, Employee.id == EmployeeSchedule.employee_id)
            .where(
                EmployeeSchedule.shift_id.in_(shift_ids),
                Employee.restaurant_id == restaurant.id,
            )
        )
        assignments = {row[0].shift_id: (row[0], row[1]) for row in rows}

    grouped: dict[str, dict] = {}
    timings_by_date = {timing.timing_date: timing for timing in timings}
    for schedule_date in (schedule_start + timedelta(days=offset) for offset in range(SCHEDULE_DAYS)):
        timing = timings_by_date.get(schedule_date)
        key = schedule_date.isoformat()
        grouped[key] = {
            "date": key,
            "open_time": timing.open_time.isoformat() if timing else None,
            "close_time": timing.close_time.isoformat() if timing else None,
            "available": timing.available if timing else False,
            "coverage": {"operating_slots": 0, "scheduled_slots": 0, "open_slots": 0, "coverage_percent": None},
            "shifts": [],
        }

    for shift in shifts:
        key = shift.shift_date.isoformat()
        assignment = assignments.get(shift.id)
        grouped[key]["shifts"].append({
            "id": shift.id,
            "start_time": shift.start_time.isoformat(),
            "end_time": shift.end_time.isoformat(),
            "ends_next_day": shift.ends_next_day,
            "status": shift.status,
            "label": shift.label,
            "assignment": None if assignment is None else {
                "id": assignment[0].id,
                "status": assignment[0].status,
                "notes": assignment[0].notes,
                "employee_id": assignment[1].id,
                "employee_name": assignment[1].name,
                "employee_role": assignment[1].role,
            },
        })

    for schedule_date, day in grouped.items():
        timing = timings_by_date.get(date.fromisoformat(schedule_date))
        if timing is None or not timing.available:
            continue
        operating = sum(shift["status"] != "unavailable" for shift in day["shifts"])
        scheduled = sum(
            shift["assignment"] is not None and shift["status"] != "unavailable"
            for shift in day["shifts"]
        )
        day["coverage"] = {
            "operating_slots": operating,
            "scheduled_slots": scheduled,
            "open_slots": operating - scheduled,
            "coverage_percent": round(scheduled / operating * 100, 1) if operating else None,
        }

    return {
        "restaurant": {"id": restaurant.id, "name": restaurant.name},
        "start_date": schedule_start.isoformat(),
        "employees": [
            {
                "id": employee.id,
                "employee_number": employee.employee_number,
                "name": employee.name,
                "role": employee.role,
            }
            for employee in employees
        ],
        "days": list(grouped.values()),
    }


async def create_timesheet_week(session: AsyncSession, start_date: date) -> dict:
    restaurant = await get_or_create_default_restaurant(session)
    latest_timing = await session.scalar(
        select(RestaurantTiming)
        .where(RestaurantTiming.restaurant_id == restaurant.id)
        .order_by(RestaurantTiming.timing_date.desc())
        .limit(1)
    )
    if not latest_timing:
        raise ValueError("Schedule has not been set up")

    return await create_timesheet_setup(
        session,
        latest_timing.open_time,
        latest_timing.close_time,
        start_date,
    )


async def assign_shift(session: AsyncSession, shift_id: int, employee_id: int, notes: str | None = None) -> dict:
    shift = await session.get(Shift, shift_id)
    employee = await session.get(Employee, employee_id)
    if shift is None:
        raise ValueError("Shift not found")
    if employee is None or not employee.active:
        raise ValueError("Employee not found or inactive")

    restaurant = await get_or_create_default_restaurant(session)
    if shift.restaurant_id != restaurant.id or employee.restaurant_id != restaurant.id:
        raise ValueError("Shift and employee must belong to the restaurant")
    if shift.status == "unavailable":
        raise ValueError("Cannot assign an unavailable shift slot")

    duplicate = await session.scalar(
        select(EmployeeSchedule).where(
            EmployeeSchedule.shift_id == shift_id,
            EmployeeSchedule.scheduled_date == shift.shift_date,
        )
    )
    if duplicate:
        raise ValueError("Shift slot is already assigned")
    conflict = await session.scalar(
        select(EmployeeSchedule).where(
            EmployeeSchedule.employee_id == employee_id,
            EmployeeSchedule.scheduled_date == shift.shift_date,
        )
    )
    if conflict:
        raise ValueError("Employee already has a shift on this date")

    assignment = EmployeeSchedule(
        employee_id=employee_id,
        shift_id=shift_id,
        scheduled_date=shift.shift_date,
        status="scheduled",
        notes=notes,
    )
    shift.status = "scheduled"
    shift.label = employee.name
    session.add(assignment)
    await session.commit()
    return await get_timesheet_schedule(session, shift.shift_date)


async def unassign_shift(session: AsyncSession, shift_id: int) -> dict:
    shift = await session.get(Shift, shift_id)
    if shift is None:
        raise ValueError("Shift not found")
    assignment = await session.scalar(
        select(EmployeeSchedule).where(
            EmployeeSchedule.shift_id == shift_id,
            EmployeeSchedule.scheduled_date == shift.shift_date,
        )
    )
    if assignment is None:
        raise ValueError("Shift slot is not assigned")

    timing = await session.scalar(
        select(RestaurantTiming).where(
            RestaurantTiming.restaurant_id == shift.restaurant_id,
            RestaurantTiming.timing_date == shift.shift_date,
        )
    )
    available = timing is not None and timing.available and _is_available(
        shift.start_time,
        timing.open_time,
        timing.close_time,
    )
    await session.delete(assignment)
    shift.status = "available" if available else "unavailable"
    shift.label = "Available" if available else "Unavailable"
    await session.commit()
    return await get_timesheet_schedule(session, shift.shift_date)


async def create_announcement(
    session: AsyncSession,
    title: str,
    body: str,
    created_by: str,
    *,
    priority: str = "normal",
    audience_role: str | None = None,
) -> dict:
    if priority not in ANNOUNCEMENT_PRIORITIES:
        raise ValueError("Invalid announcement priority")
    if not title.strip() or not body.strip() or not created_by.strip():
        raise ValueError("Announcement title, body and creator are required")

    restaurant = await get_or_create_default_restaurant(session)
    announcement = TeamAnnouncement(
        restaurant_id=restaurant.id,
        title=title.strip(),
        body=body.strip(),
        priority=priority,
        audience_role=audience_role.strip() if audience_role else None,
        created_by=created_by.strip(),
    )
    session.add(announcement)
    await session.commit()
    await session.refresh(announcement)
    return _serialize_announcement(announcement, 0)


async def list_announcements(session: AsyncSession, role: str | None = None) -> dict:
    restaurant = await get_or_create_default_restaurant(session)
    query = select(TeamAnnouncement).where(TeamAnnouncement.restaurant_id == restaurant.id)
    if role:
        query = query.where(
            (TeamAnnouncement.audience_role.is_(None)) | (TeamAnnouncement.audience_role == role)
        )
    announcements = (await session.scalars(query.order_by(TeamAnnouncement.published_at.desc()))).all()
    acknowledgments = (await session.scalars(select(AnnouncementAcknowledgment))).all()
    counts: dict[int, int] = {}
    for acknowledgment in acknowledgments:
        counts[acknowledgment.announcement_id] = counts.get(acknowledgment.announcement_id, 0) + 1

    return {
        "restaurant": {"id": restaurant.id, "name": restaurant.name},
        "announcements": [
            _serialize_announcement(announcement, counts.get(announcement.id, 0))
            for announcement in announcements
        ],
    }


async def acknowledge_announcement(session: AsyncSession, announcement_id: int, employee_id: int) -> dict:
    announcement = await session.get(TeamAnnouncement, announcement_id)
    employee = await session.get(Employee, employee_id)
    if announcement is None:
        raise ValueError("Announcement not found")
    if employee is None:
        raise ValueError("Employee not found")

    existing = await session.scalar(
        select(AnnouncementAcknowledgment).where(
            AnnouncementAcknowledgment.announcement_id == announcement_id,
            AnnouncementAcknowledgment.employee_id == employee_id,
        )
    )
    if existing:
        raise ValueError("Announcement already acknowledged")

    session.add(AnnouncementAcknowledgment(
        announcement_id=announcement_id,
        employee_id=employee_id,
    ))
    await session.commit()
    return {"announcement_id": announcement_id, "employee_id": employee_id, "acknowledged": True}


def _serialize_announcement(announcement: TeamAnnouncement, acknowledgment_count: int) -> dict:
    return {
        "id": announcement.id,
        "title": announcement.title,
        "body": announcement.body,
        "priority": announcement.priority,
        "audience_role": announcement.audience_role,
        "created_by": announcement.created_by,
        "published_at": announcement.published_at.isoformat(),
        "acknowledgment_count": acknowledgment_count,
    }
