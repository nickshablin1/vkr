from fastapi import APIRouter, HTTPException, status, Query
from fastapi.responses import JSONResponse
from typing import Optional
from datetime import datetime, time, timedelta

from repository.users import UserRepository, ShiftsRepository
from repository.sessions import SessionsRepository, SessionConflictError
from schemas.users import SUserCreate, SUserLogin, SUserOut, SUserUpdate, SUserUpdateBulk, SUserCorrectionOut, SShiftOut, SShiftsCreateBulk, SShiftsUpdateBulk, SShiftsDeleteBulk
from schemas.sessions import SSessionOut, SSessionCreateBulk, SSessionUpdateBulk, SSessionDeleteBulk


router = APIRouter(
    prefix="/v1/users",
    tags=["users"],
)

@router.post(
    path="/register",
    name="Register",
)
async def create_user(
        data: SUserCreate
):
    user = await UserRepository.create_user(data)
    return {"success": True, "user_id": user.id}

@router.post(
    path="/login",
    name="Login",
)
async def login(
        data: SUserLogin
):
    """
    Авторизация пользователя БЕЗ токенов
    """
    user = await UserRepository.user_login(data)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Неверный логин или пароль"
        )
    payload = {
        "success": True,
        "supervisor_id": user.id,
        "role": user.role,
        "user": {
            "id": user.id,
            "login": user.login,
            "full_name": user.full_name,
            "role": user.role,
        },
    }
    response = JSONResponse(payload)
    response.set_cookie("auth_user", str(user.id), httponly=True, samesite="lax")
    response.set_cookie("auth_role", str(user.role), httponly=True, samesite="lax")
    return response

# Эндпоинт logout, связанный с токенами, удален

# Эндпоинт validate_token удален

# Эндпоинт получения токенов пользователя удален

# Эндпоинт получения всех токенов удален

# Эндпоинт статистики токенов удален


# Sessions endpoints (bulk only)
@router.post(
    path="/sessions",
    name="Create Sessions",
    response_model=list[SSessionOut],
)
async def create_sessions(data: SSessionCreateBulk):
    created = await SessionsRepository.create_bulk(data)
    return created


@router.patch(
    path="/sessions",
    name="Update Sessions",
    response_model=list[SSessionOut],
)
async def update_sessions(data: SSessionUpdateBulk):
    try:
        updated = await SessionsRepository.update_bulk(data)
        return updated
    except SessionConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Сессии уже имеют указанные значения для токенов: {', '.join(e.tokens)}"
        )


@router.delete(
    path="/sessions",
    name="Delete Sessions",
)
async def delete_sessions(data: SSessionDeleteBulk):
    deleted_count = await SessionsRepository.delete_bulk(data)
    return {"deleted_count": deleted_count}


@router.get(
    path="/sessions",
    name="Get Sessions",
    response_model=list[SSessionOut],
)
async def get_sessions(
    token: Optional[str] = Query(None),
    user_id: Optional[int] = Query(None),
    line_id: Optional[int] = Query(None),
    shift_id: Optional[int] = Query(None),
    created_at: Optional[datetime] = Query(None),
    is_active: Optional[bool] = Query(None),
    validate_activity: bool = Query(
        True,
        description="Включить проверку актуальности активных сессий по created_at и shift (учёт перехода через сутки)"
    ),
):
    sessions = await SessionsRepository.get(
        token=token,
        user_id=user_id,
        line_id=line_id,
        shift_id=shift_id,
        created_at=created_at,
        is_active=is_active,
    )
    # Опциональная проверка актуальности активных сессий по окну смены
    if validate_activity and sessions:
        now = datetime.now()
        updates_payload: list[dict] = []

        # Кэш смен по id, чтобы не ходить в БД повторно
        shifts_cache: dict[int, tuple[Optional[time], Optional[time]]] = {}

        for s in sessions:
            if not getattr(s, "is_active", False):
                continue

            # 1) Проверка возраста сессии по created_at (если старше 11 часов — деактивируем)
            created_at_val = getattr(s, "created_at", None)
            if created_at_val is not None:
                age_seconds = (now - created_at_val).total_seconds()
                if age_seconds > 11 * 3600:
                    updates_payload.append({
                        "token": getattr(s, "token"),
                        "is_active": False,
                    })
                    setattr(s, "is_active", False)
                    # Уже деактивирована — к проверке смены не переходим
                    continue

            shift_key = getattr(s, "shift_id", None)
            if not shift_key:
                continue

            # Получаем время начала/окончания смены
            if shift_key in shifts_cache:
                starts_at, ends_at = shifts_cache[shift_key]
            else:
                shifts = await ShiftsRepository.get_shifts(id=shift_key)
                shift = shifts[0] if shifts else None
                starts_at = getattr(shift, "starts_at", None) if shift else None
                ends_at = getattr(shift, "ends_at", None) if shift else None
                shifts_cache[shift_key] = (starts_at, ends_at)

            if not starts_at or not ends_at:
                # Если смена неопределена — пропускаем проверку
                continue

            created_dt = getattr(s, "created_at", None)
            if created_dt is None:
                continue

            base_date = created_dt.date()

            # Формируем окно смены так, чтобы created_at гарантированно попадал внутрь
            if ends_at >= starts_at:
                # Смена без перехода через сутки
                start_dt = datetime.combine(base_date, starts_at)
                end_dt = datetime.combine(base_date, ends_at)
            else:
                # Ночная смена (переход через сутки)
                # Сначала предполагаем, что база — текущая дата created_at
                start_dt = datetime.combine(base_date, starts_at)
                end_dt = datetime.combine(base_date + timedelta(days=1), ends_at)

                # Если created_at не попал в это окно (случай: создано после полуночи),
                # якорим окно на предыдущие сутки
                if not (start_dt <= created_dt <= end_dt):
                    base_date = base_date - timedelta(days=1)
                    start_dt = datetime.combine(base_date, starts_at)
                    end_dt = datetime.combine(base_date + timedelta(days=1), ends_at)

            # Проверяем, попадает ли текущее время в окно смены, привязанное к дате создания
            if not (start_dt <= now <= end_dt):
                # Сессия больше не актуальна — деактивируем
                updates_payload.append({
                    "token": getattr(s, "token"),
                    "is_active": False,
                })
                # Обновим статус в возвращаемом списке
                setattr(s, "is_active", False)

        if updates_payload:
            await SessionsRepository.update_bulk(
                SSessionUpdateBulk(sessions=updates_payload)
            )

        # Если был задан фильтр по активности — обновим результат согласно фильтру
        if is_active is not None:
            sessions = await SessionsRepository.get(
                token=token,
                user_id=user_id,
                line_id=line_id,
                shift_id=shift_id,
                created_at=created_at,
                is_active=is_active,
            )

    return sessions

# Админский эндпоинт очистки токенов удален

@router.patch(
    path="/modify/{user_id}",
    name="Modify User",
    response_model=SUserOut,
)
async def modify_user(
    user_id: int,
    user_update: SUserUpdate,
    corrector: str
):
    """
    Обновить одного пользователя
    
    Поддерживает обновление следующих полей:
    - full_name: полное имя
    - login: логин
    - password: пароль
    - is_active: активность
    - role: роль
    
    Все изменения логируются в таблицу users_correction
    """
    try:
        # Устанавливаем user_id из URL
        user_update.user_id = user_id
        
        updated_user = await UserRepository.update_user(user_id, user_update, corrector)
        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Пользователь с ID {user_id} не найден"
            )
        
        return updated_user
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка обновления пользователя: {str(e)}"
        )


@router.patch(
    path="/modify_bulk",
    name="Modify Users Bulk",
    response_model=list[SUserOut],
)
async def modify_users_bulk(
    data: SUserUpdateBulk
):
    """
    Массовое обновление пользователей
    
    Позволяет обновить несколько пользователей одновременно.
    Все изменения логируются в таблицу users_correction с указанием корректора.
    
    Пример запроса:
    {
        "users": [
            {
                "user_id": 1,
                "is_active": false,
                "role": "supervisor"
            },
            {
                "user_id": 2,
                "full_name": "Новое имя"
            }
        ],
        "corrector": "admin"
    }
    """
    try:
        updated_users = await UserRepository.update_users_bulk(data)
        return updated_users
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка массового обновления пользователей: {str(e)}"
        )


@router.get(
    path="",
    name="Get Users",
    response_model=list[SUserOut],
)
async def get_users(
    is_active: Optional[bool] = Query(None, description="Фильтр по активности пользователей"),
    role: Optional[str] = Query(None, description="Фильтр по роли пользователя")
):
    """
    Получить всех пользователей
    
    Поддерживает фильтрацию по:
    - is_active: активность пользователя (true/false)
    - role: роль пользователя
    """
    try:
        # Получаем всех пользователей
        users = await UserRepository.get_all_users()
        
        # Применяем фильтры
        if is_active is not None:
            users = [user for user in users if user.is_active == is_active]
        
        if role is not None:
            users = [user for user in users if user.role == role]
        
        return users
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка получения пользователей: {str(e)}"
        )


@router.get(
    path="/corrections",
    response_model=list[SUserCorrectionOut],
    name="Get User Corrections",
)
async def get_user_corrections(
    user_id: Optional[int] = Query(None, description="ID пользователя для фильтрации"),
    corrector: Optional[str] = Query(None, description="Имя корректора для фильтрации"),
    from_date: Optional[datetime] = Query(None, description="Начальная дата (включительно)"),
    to_date: Optional[datetime] = Query(None, description="Конечная дата (включительно)"),
):
    """
    Получить список корректировок пользователей с возможностью фильтрации по:
    - ID пользователя
    - корректору
    - диапазону дат
    
    Все параметры фильтрации опциональны. Если параметр не указан, фильтрация по нему не производится.
    Результаты сортируются по дате коррекции в обратном порядке (сначала новые).
    """
    try:
        corrections = await UserRepository.get_user_corrections(
            user_id=user_id,
            corrector=corrector,
            from_date=from_date,
            to_date=to_date
        )
        return corrections
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка получения корректировок: {str(e)}"
        )


# Shifts endpoints (bulk only)
@router.post(
    path="/shifts",
    name="Create Shifts",
    response_model=list[SShiftOut],
)
async def create_shifts_bulk(data: SShiftsCreateBulk):
    shifts = await ShiftsRepository.create_shifts_bulk(data)
    return shifts

@router.patch(
    path="/shifts",
    name="Update Shifts",
    response_model=list[SShiftOut],
)
async def update_shifts_bulk(data: SShiftsUpdateBulk):
    shifts = await ShiftsRepository.update_shifts_bulk(data)
    return shifts

@router.delete(
    path="/shifts",
    name="Delete Shifts",
)
async def delete_shifts_bulk(data: SShiftsDeleteBulk):
    deleted_count = await ShiftsRepository.delete_shifts_bulk(data)
    return {"deleted_count": deleted_count}


@router.get(
    path="/shifts",
    name="Get Shifts",
    response_model=list[SShiftOut],
)
async def get_shifts(
    id: Optional[int] = Query(None, description="ID смены"),
    name: Optional[str] = Query(None, description="Название смены"),
    created_at: Optional[datetime] = Query(None, description="Дата создания"),
    starts_at: Optional[time] = Query(None, description="Время начала (time)"),
    ends_at: Optional[time] = Query(None, description="Время окончания (time)"),
    is_active: Optional[bool] = Query(None, description="Активна ли смена")
):
    shifts = await ShiftsRepository.get_shifts(
        id=id,
        name=name,
        created_at=created_at,
        starts_at=starts_at,
        ends_at=ends_at,
        is_active=is_active,
    )
    return shifts





