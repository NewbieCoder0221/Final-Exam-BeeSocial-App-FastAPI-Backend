"""Starter content so the feed is not empty on the first run.
The starter accounts have an unusable password, so nobody can log in as them."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Like, Post, Reply, User, utcnow

UNUSABLE_PASSWORD = "!"


def seed_starter_content(db: Session) -> None:
    if db.scalar(select(User).where(User.username == "hive_team")):
        return

    def make(username, name, color):
        user = User(username=username, display_name=name, color=color, password_hash=UNUSABLE_PASSWORD)
        db.add(user)
        return user

    hive = make("hive_team", "BEESocial Team", "#c65d1e")
    mika = make("mika", "Mika", "#7a3b5e")
    jun = make("jun", "Jun", "#6b6b1f")
    lea = make("lea", "Lea", "#9a6a12")
    db.flush()

    now = utcnow()
    hour = timedelta(hours=1)
    p1 = Post(author_id=hive.id, text="Welcome to the hive. Your buzzes live in the BEESocial database, and you can download or delete them any time.",
              created_at=now - 30 * hour)
    p2 = Post(author_id=mika.id, text="Reminder to myself. A good bee reads the privacy page before trusting any app with her honey.",
              created_at=now - 8 * hour)
    p3 = Post(author_id=jun.id, anonymous=True, text="Sometimes I just want to share a thought without my name attached. This anonymous buzz option is nice.",
              created_at=now - 5 * hour)
    p4 = Post(author_id=lea.id, text="Finished my first multi page website today. HTML, CSS and JavaScript are starting to make sense. Busy as a bee this week.",
              created_at=now - 1 * hour)
    db.add_all([p1, p2, p3, p4])
    db.flush()

    db.add_all([
        Reply(post_id=p1.id, author_id=mika.id, text="Love the honeycomb look. It feels so warm.", created_at=now - 28 * hour),
        Reply(post_id=p3.id, author_id=lea.id, text="Same here. Sometimes a quiet buzz is the best buzz.", created_at=now - 4 * hour),
        Like(user_id=mika.id, post_id=p1.id), Like(user_id=jun.id, post_id=p1.id),
        Like(user_id=lea.id, post_id=p2.id),
        Like(user_id=mika.id, post_id=p3.id), Like(user_id=lea.id, post_id=p3.id), Like(user_id=hive.id, post_id=p3.id),
    ])
    db.commit()
