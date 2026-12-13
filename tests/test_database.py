import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from backend.models import Block, Follow, Like, Post, SavedPost, User


def add_user(session, username="nishtha", email="nishtha@example.test"):
    user = User(
        username=username,
        email=email,
        password_hash="test-only-hash",
        display_name=username.title(),
    )
    session.add(user)
    session.flush()
    return user


def test_migration_creates_expected_tables(database, expected_tables):
    engine, _ = database
    assert expected_tables.issubset(set(inspect(engine).get_table_names()))


def test_database_persists_user_between_sessions(database):
    _, Session = database
    with Session() as session:
        add_user(session)
        session.commit()
    with Session() as session:
        user = session.scalar(select(User).where(User.username == "nishtha"))
        assert user is not None
        assert user.password_hash == "test-only-hash"
        assert user.email == "nishtha@example.test"


def test_sqlite_enforces_foreign_keys(database):
    engine, Session = database
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1
    with Session() as session:
        session.add(Post(author_id=999, image_path="missing-user.svg", caption="invalid"))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()


def test_duplicate_relationships_and_self_relations_are_rejected(database):
    _, Session = database
    with Session() as session:
        first = add_user(session, "aryan", "aryan@example.test")
        second = add_user(session, "yash", "yash@example.test")
        post = Post(author_id=first.id, image_path="demo.svg", caption="test")
        session.add(post)
        session.flush()
        session.add(Like(user_id=second.id, post_id=post.id))
        session.add(Follow(follower_id=second.id, followed_id=first.id))
        session.add(SavedPost(user_id=second.id, post_id=post.id))
        session.add(Block(blocker_id=second.id, blocked_id=first.id))
        session.commit()
        duplicates = [
            Like(user_id=second.id, post_id=post.id),
            Follow(follower_id=second.id, followed_id=first.id),
            SavedPost(user_id=second.id, post_id=post.id),
            Block(blocker_id=second.id, blocked_id=first.id),
        ]
        for duplicate in duplicates:
            session.add(duplicate)
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
        session.add(Follow(follower_id=first.id, followed_id=first.id))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(Block(blocker_id=first.id, blocked_id=first.id))
        with pytest.raises(IntegrityError):
            session.commit()


def test_usernames_and_emails_are_unique(database):
    _, Session = database
    with Session() as session:
        add_user(session)
        session.commit()
        session.add(User(username="nishtha", email="other@example.test", password_hash="hash", display_name="Other"))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(User(username="nishtha2", email="nishtha@example.test", password_hash="hash", display_name="Other"))
        with pytest.raises(IntegrityError):
            session.commit()
