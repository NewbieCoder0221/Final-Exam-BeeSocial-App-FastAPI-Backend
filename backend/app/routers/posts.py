from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import Like, Post, Reply, User
from ..schemas import LikeOut, PostCreate, PostOut, ReplyCreate, ReplyOut
from ..serializers import post_out, reply_out

router = APIRouter(prefix="/posts", tags=["Buzzes"])

NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "That buzz does not exist.")


def _load_post(db: Session, post_id: int) -> Post:
    stmt = (select(Post).where(Post.id == post_id)
            .options(joinedload(Post.author), selectinload(Post.likes),
                     selectinload(Post.replies).joinedload(Reply.author)))
    post = db.scalar(stmt)
    if post is None:
        raise NOT_FOUND
    return post


@router.get("", response_model=list[PostOut], summary="The feed")
def list_posts(
    search: str | None = Query(None, max_length=100, description="Only buzzes containing this text."),
    sort: Literal["newest", "honey"] = Query("newest", description="`honey` = most honey first."),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Needs a login. Anonymous buzzes come with `author: null`."""
    stmt = select(Post).options(joinedload(Post.author), selectinload(Post.likes),
                                selectinload(Post.replies).joinedload(Reply.author))
    if search and search.strip():
        term = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(Post.text.ilike(f"%{term}%", escape="\\"))
    if sort == "honey":
        honey = select(func.count()).select_from(Like).where(Like.post_id == Post.id).correlate(Post).scalar_subquery()
        stmt = stmt.order_by(honey.desc(), Post.created_at.desc(), Post.id.desc())
    else:
        stmt = stmt.order_by(Post.created_at.desc(), Post.id.desc())
    stmt = stmt.limit(limit).offset(offset)
    return [post_out(p, user) for p in db.scalars(stmt).all()]


@router.post("", response_model=PostOut, status_code=status.HTTP_201_CREATED, summary="Post a buzz")
def create_post(data: PostCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    post = Post(author_id=user.id, text=data.text, anonymous=data.anonymous)
    db.add(post)
    db.commit()
    return post_out(_load_post(db, post.id), user)


@router.get("/{post_id}", response_model=PostOut, summary="One buzz")
def read_post(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return post_out(_load_post(db, post_id), user)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a buzz",
               responses={403: {"description": "Not your buzz"}})
def delete_post(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """**Authorization:** only the buzz owner or an admin. Replies and honey go with it."""
    post = _load_post(db, post_id)
    if post.author_id != user.id and user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only delete your own buzzes.")
    db.delete(post)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Honey ----------

def _like_count(db: Session, post_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Like).where(Like.post_id == post_id))


@router.put("/{post_id}/like", response_model=LikeOut, summary="Give honey")
def give_honey(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Safe to repeat: giving honey twice still counts once."""
    _load_post(db, post_id)
    if db.get(Like, (user.id, post_id)) is None:
        db.add(Like(user_id=user.id, post_id=post_id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    return LikeOut(liked=True, like_count=_like_count(db, post_id))


@router.delete("/{post_id}/like", response_model=LikeOut, summary="Take my honey back")
def remove_honey(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _load_post(db, post_id)
    like = db.get(Like, (user.id, post_id))
    if like is not None:
        db.delete(like)
        db.commit()
    return LikeOut(liked=False, like_count=_like_count(db, post_id))


# ---------- Replies ----------

@router.post("/{post_id}/replies", response_model=ReplyOut, status_code=status.HTTP_201_CREATED,
             summary="Reply to a buzz")
def create_reply(post_id: int, data: ReplyCreate, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    post = _load_post(db, post_id)
    reply = Reply(post_id=post_id, author_id=user.id, text=data.text, anonymous=data.anonymous)
    reply.author = user
    db.add(reply)
    db.commit()
    return reply_out(reply, post, user)


@router.delete("/{post_id}/replies/{reply_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Remove a reply", responses={403: {"description": "Not allowed"}})
def delete_reply(post_id: int, reply_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """**Authorization:** the reply writer, the owner of the buzz, or an admin."""
    post = _load_post(db, post_id)
    reply = db.get(Reply, reply_id)
    if reply is None or reply.post_id != post_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That reply does not exist.")
    if user.id not in (reply.author_id, post.author_id) and user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot remove this reply.")
    db.delete(reply)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
