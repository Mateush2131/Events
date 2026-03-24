from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_organizer, get_current_user, get_current_user_optional
from app.models import Event, Registration, RegistrationStatus, User
from app.schemas import EventCreate, EventPublic, EventUpdate, ParticipantPublic

router = APIRouter(prefix="/events", tags=["events"])


def _to_utc_aware(dt: datetime) -> datetime:
    """SQLite часто отдаёт naive UTC — приводим к aware для сравнений с now()."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _count_active_regs(db: Session, event_id: int) -> int:
    q = select(func.count(Registration.id)).where(
        Registration.event_id == event_id,
        Registration.status == RegistrationStatus.registered,
    )
    return int(db.execute(q).scalar_one() or 0)


def _event_to_public(
    e: Event,
    *,
    registered_count: int,
    current_user_id: int | None = None,
    user_registration: Registration | None = None,
) -> EventPublic:
    spots = max(0, e.max_participants - registered_count)
    is_reg = None
    if current_user_id is not None:
        is_reg = user_registration is not None and user_registration.status == RegistrationStatus.registered
    return EventPublic(
        id=e.id,
        title=e.title,
        description=e.description,
        location=e.location,
        starts_at=e.starts_at,
        ends_at=e.ends_at,
        max_participants=e.max_participants,
        organizer_id=e.organizer_id,
        created_at=e.created_at,
        registered_count=registered_count,
        is_registered=is_reg,
        spots_left=spots,
    )


@router.get("/mine/organized", response_model=list[EventPublic])
def my_organized_events(
    db: Session = Depends(get_db),
    organizer: User = Depends(get_current_organizer),
):
    events = db.execute(
        select(Event).where(Event.organizer_id == organizer.id).order_by(Event.starts_at.desc())
    ).scalars().all()
    result = []
    for e in events:
        cnt = _count_active_regs(db, e.id)
        reg = db.execute(
            select(Registration).where(Registration.event_id == e.id, Registration.user_id == organizer.id)
        ).scalar_one_or_none()
        result.append(_event_to_public(e, registered_count=cnt, current_user_id=organizer.id, user_registration=reg))
    return result


@router.get("", response_model=list[EventPublic])
def list_events(
    db: Session = Depends(get_db),
    current: User | None = Depends(get_current_user_optional),
    upcoming: bool = Query(True, description="Только будущие и текущие по дате начала"),
):
    q = select(Event).order_by(Event.starts_at.asc())
    if upcoming:
        # SQLite хранит даты без tz; сравниваем с naive UTC, чтобы не ловить ошибки драйвера
        now_naive_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        q = q.where(Event.ends_at >= now_naive_utc)
    events = db.execute(q).scalars().all()
    uid = current.id if current else None
    result: list[EventPublic] = []
    for e in events:
        cnt = _count_active_regs(db, e.id)
        reg = None
        if uid is not None:
            reg = db.execute(
                select(Registration).where(Registration.event_id == e.id, Registration.user_id == uid)
            ).scalar_one_or_none()
        result.append(_event_to_public(e, registered_count=cnt, current_user_id=uid, user_registration=reg))
    return result


@router.get("/{event_id}", response_model=EventPublic)
def get_event(
    event_id: int,
    db: Session = Depends(get_db),
    current: User | None = Depends(get_current_user_optional),
):
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")
    cnt = _count_active_regs(db, event_id)
    uid = current.id if current else None
    reg = None
    if uid is not None:
        reg = db.execute(
            select(Registration).where(Registration.event_id == event_id, Registration.user_id == uid)
        ).scalar_one_or_none()
    return _event_to_public(e, registered_count=cnt, current_user_id=uid, user_registration=reg)


@router.post("", response_model=EventPublic)
def create_event(
    body: EventCreate,
    db: Session = Depends(get_db),
    organizer: User = Depends(get_current_organizer),
):
    if _to_utc_aware(body.ends_at) <= _to_utc_aware(body.starts_at):
        raise HTTPException(status_code=400, detail="Время окончания должно быть позже начала")
    e = Event(
        title=body.title,
        description=body.description,
        location=body.location,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        max_participants=body.max_participants,
        organizer_id=organizer.id,
    )
    db.add(e)
    db.commit()
    db.refresh(e)
    return _event_to_public(e, registered_count=0, current_user_id=organizer.id, user_registration=None)


@router.put("/{event_id}", response_model=EventPublic)
def update_event(
    event_id: int,
    body: EventUpdate,
    db: Session = Depends(get_db),
    organizer: User = Depends(get_current_organizer),
):
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")
    if e.organizer_id != organizer.id:
        raise HTTPException(status_code=403, detail="Можно редактировать только свои мероприятия")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(e, k, v)
    if _to_utc_aware(e.ends_at) <= _to_utc_aware(e.starts_at):
        raise HTTPException(status_code=400, detail="Время окончания должно быть позже начала")
    cnt = _count_active_regs(db, event_id)
    if e.max_participants < cnt:
        raise HTTPException(
            status_code=400,
            detail=f"Лимит мест ({e.max_participants}) меньше числа уже зарегистрированных ({cnt})",
        )
    db.commit()
    db.refresh(e)
    reg = db.execute(
        select(Registration).where(Registration.event_id == event_id, Registration.user_id == organizer.id)
    ).scalar_one_or_none()
    return _event_to_public(e, registered_count=cnt, current_user_id=organizer.id, user_registration=reg)


@router.delete("/{event_id}", status_code=204)
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    organizer: User = Depends(get_current_organizer),
):
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")
    if e.organizer_id != organizer.id:
        raise HTTPException(status_code=403, detail="Можно удалять только свои мероприятия")
    db.delete(e)
    db.commit()
    return None


@router.post("/{event_id}/register", response_model=EventPublic)
def register_for_event(
    event_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
):
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")
    now = datetime.now(timezone.utc)
    if _to_utc_aware(e.ends_at) < now:
        raise HTTPException(status_code=400, detail="Регистрация на прошедшее мероприятие недоступна")

    existing = db.execute(
        select(Registration).where(Registration.event_id == event_id, Registration.user_id == current.id)
    ).scalar_one_or_none()

    if existing:
        if existing.status == RegistrationStatus.registered:
            raise HTTPException(status_code=400, detail="Вы уже зарегистрированы")
        existing.status = RegistrationStatus.registered
        existing.registered_at = datetime.now(timezone.utc)
    else:
        cnt = _count_active_regs(db, event_id)
        if cnt >= e.max_participants:
            raise HTTPException(status_code=400, detail="Мест больше нет")
        db.add(
            Registration(
                user_id=current.id,
                event_id=event_id,
                status=RegistrationStatus.registered,
            )
        )
    db.commit()

    cnt = _count_active_regs(db, event_id)
    db.refresh(e)
    reg = db.execute(
        select(Registration).where(Registration.event_id == event_id, Registration.user_id == current.id)
    ).scalar_one()
    return _event_to_public(e, registered_count=cnt, current_user_id=current.id, user_registration=reg)


@router.delete("/{event_id}/register", response_model=EventPublic)
def cancel_registration(
    event_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
):
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")
    existing = db.execute(
        select(Registration).where(Registration.event_id == event_id, Registration.user_id == current.id)
    ).scalar_one_or_none()
    if existing is None or existing.status != RegistrationStatus.registered:
        raise HTTPException(status_code=400, detail="Активная регистрация не найдена")
    existing.status = RegistrationStatus.cancelled
    db.commit()
    cnt = _count_active_regs(db, event_id)
    db.refresh(e)
    reg = db.execute(
        select(Registration).where(Registration.event_id == event_id, Registration.user_id == current.id)
    ).scalar_one_or_none()
    return _event_to_public(e, registered_count=cnt, current_user_id=current.id, user_registration=reg)


@router.get("/{event_id}/participants", response_model=list[ParticipantPublic])
def list_participants_route(
    event_id: int,
    db: Session = Depends(get_db),
    organizer: User = Depends(get_current_organizer),
):
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")
    if e.organizer_id != organizer.id:
        raise HTTPException(status_code=403, detail="Список участников доступен только организатору мероприятия")

    rows = db.execute(
        select(Registration, User)
        .join(User, User.id == Registration.user_id)
        .where(
            Registration.event_id == event_id,
            Registration.status == RegistrationStatus.registered,
        )
        .order_by(Registration.registered_at.asc())
    ).all()

    return [
        ParticipantPublic(
            user_id=u.id,
            username=u.username,
            full_name=u.full_name,
            email=u.email,
            registered_at=r.registered_at,
            status=r.status,
        )
        for r, u in rows
    ]
