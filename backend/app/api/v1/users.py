from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import DbSessionDep, get_current_user, require_verified_user
from app.api.v1.auth import _clear_refresh_cookie
from app.models.user import User
from app.schemas.user import ProfileUpdate, UserResponse
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])
Verified = Annotated[User, Depends(require_verified_user)]


@router.get("/me", response_model=UserResponse)
async def me(user: Annotated[User, Depends(get_current_user)], db: DbSessionDep) -> User:
    return await user_service.get_profile(db, user.id)


@router.patch("/me", response_model=UserResponse)
async def edit_me(payload: ProfileUpdate, user: Verified, db: DbSessionDep) -> User:
    return await user_service.update_profile(db, user.id, payload)


@router.delete("/me", status_code=204)
async def delete_me(user: Verified, db: DbSessionDep, response: Response) -> None:
    await user_service.delete_account(db, user.id)
    _clear_refresh_cookie(response)
