from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .. import config
from ..database import get_db
from ..deps import get_current_user
from ..models import Like, Post, Reply, User
from ..schemas import (ExportBuzz, ExportOut, ExportReply, PasswordChange, PostOut,
                       ProfileUpdate, StatsOut, TokenOut, UserOut)
from ..security import create_access_token, hash_password, verify_password
from ..serializers import post_out

router = APIRouter(prefix="/users/me", tags=["My account"])


@router.get("", response_model=UserOut, summary="Who am I?")
def read_me(user: User = Depends(get_current_user)):
    return user


@router.patch("", response_model=UserOut, summary="Edit my profile")
def update_me(data: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Send only the fields you want to change: `display_name`, `bio`, `color`."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    return user


@router.post("/password", response_model=TokenOut, summary="Change my password",
             responses={400: {"description": "Current password is wrong"}})
def change_password(data: PasswordChange, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Needs the current password. All older tokens stop working, and a fresh token
    for this session is returned."""
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is wrong.")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    db.commit()
    return TokenOut(access_token=create_access_token(user.id, user.token_version),
                    expires_in=config.ACCESS_TOKEN_MINUTES * 60)


@router.get("/posts", response_model=list[PostOut], summary="My buzzes")
def my_posts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = (select(Post).where(Post.author_id == user.id)
            .options(joinedload(Post.author), selectinload(Post.likes),
                     selectinload(Post.replies).joinedload(Reply.author))
            .order_by(Post.created_at.desc(), Post.id.desc()))
    return [post_out(p, user) for p in db.scalars(stmt).all()]


@router.get("/stats", response_model=StatsOut, summary="My profile numbers")
def my_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    buzzes = db.scalar(select(func.count()).select_from(Post).where(Post.author_id == user.id))
    anonymous = db.scalar(select(func.count()).select_from(Post)
                          .where(Post.author_id == user.id, Post.anonymous.is_(True)))
    replies = db.scalar(select(func.count()).select_from(Reply).where(Reply.author_id == user.id))
    honey = db.scalar(select(func.count()).select_from(Like).join(Post, Post.id == Like.post_id)
                      .where(Post.author_id == user.id))
    return StatsOut(buzzes=buzzes, replies=replies, honey_received=honey, anonymous_buzzes=anonymous)


@router.get("/export", response_model=ExportOut, summary="Download my data")
def export_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everything the app stores about you. The password hash is not included."""
    posts = db.scalars(select(Post).where(Post.author_id == user.id)
                       .options(selectinload(Post.likes), selectinload(Post.replies))
                       .order_by(Post.created_at)).all()
    replies = db.scalars(select(Reply).where(Reply.author_id == user.id).order_by(Reply.created_at)).all()
    return ExportOut(
        exported_on=datetime.now(timezone.utc),
        profile=UserOut.model_validate(user),
        buzzes=[ExportBuzz(id=p.id, text=p.text, anonymous=p.anonymous, created_at=p.created_at,
                           honey=len(p.likes), replies=len(p.replies)) for p in posts],
        replies=[ExportReply(id=r.id, buzz_id=r.post_id, text=r.text, anonymous=r.anonymous,
                             created_at=r.created_at) for r in replies],
    )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="Delete my account")
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Removes the account, its buzzes, its replies, and its honey. Cannot be undone."""
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
