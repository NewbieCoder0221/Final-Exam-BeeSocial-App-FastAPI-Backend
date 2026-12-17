"""Turns database rows into API responses for one viewer.

This is where anonymity is protected. An anonymous buzz or reply is sent
with author = null to EVERYONE, including the browser's network tab. The owner
is told with is_owner instead."""
from .models import Post, Reply, User
from .schemas import PostOut, ReplyOut, UserPublic


def _author(item, ) -> UserPublic | None:
    return None if item.anonymous else UserPublic.model_validate(item.author)


def reply_out(reply: Reply, post: Post, viewer: User) -> ReplyOut:
    is_owner = reply.author_id == viewer.id
    return ReplyOut(
        id=reply.id,
        post_id=reply.post_id,
        author=_author(reply),
        anonymous=reply.anonymous,
        text=reply.text,
        created_at=reply.created_at,
        is_owner=is_owner,
        can_delete=is_owner or post.author_id == viewer.id or viewer.role == "admin",
    )


def post_out(post: Post, viewer: User) -> PostOut:
    is_owner = post.author_id == viewer.id
    return PostOut(
        id=post.id,
        author=_author(post),
        anonymous=post.anonymous,
        text=post.text,
        created_at=post.created_at,
        like_count=len(post.likes),
        liked_by_me=any(like.user_id == viewer.id for like in post.likes),
        reply_count=len(post.replies),
        is_owner=is_owner,
        can_delete=is_owner or viewer.role == "admin",
        replies=[reply_out(r, post, viewer) for r in post.replies],
    )
