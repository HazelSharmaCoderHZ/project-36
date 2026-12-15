from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

LEGACY_REVISION = "f27b86fdd538"


def test_day7_migration_preserves_legacy_users_posts_and_accepts_existing_follows(tmp_path, monkeypatch):
    database_path = tmp_path / "legacy-vibly.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(database_path))
    config = Config("alembic.ini")

    command.upgrade(config, LEGACY_REVISION)
    engine = create_engine(f"sqlite+pysqlite:///{database_path.as_posix()}")
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO users (username, email, password_hash, display_name, created_at, updated_at) "
            "VALUES ('legacy_owner', 'legacy@example.test', 'argon2-hash-placeholder', 'Legacy Owner', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))
        connection.execute(text(
            "INSERT INTO users (username, email, password_hash, display_name, created_at, updated_at) "
            "VALUES ('legacy_follower', 'follower@example.test', 'argon2-hash-placeholder', 'Legacy Follower', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))
        connection.execute(text(
            "INSERT INTO posts (author_id, image_path, caption, created_at, updated_at) "
            "VALUES (1, 'legacy-image.png', 'Existing caption', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))
        connection.execute(text(
            "INSERT INTO comments (post_id, author_id, body, created_at, updated_at) "
            "VALUES (1, 2, 'Existing comment', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))
        connection.execute(text(
            "INSERT INTO likes (user_id, post_id, created_at) VALUES (2, 1, CURRENT_TIMESTAMP)"
        ))
        connection.execute(text(
            "INSERT INTO follows (follower_id, followed_id, created_at) VALUES (2, 1, CURRENT_TIMESTAMP)"
        ))
    engine.dispose()

    command.upgrade(config, "head")
    engine = create_engine(f"sqlite+pysqlite:///{database_path.as_posix()}")
    with engine.connect() as connection:
        user_rows = connection.execute(text("SELECT id, username, is_test_account, is_private, comment_permission FROM users ORDER BY id")).all()
        post_row = connection.execute(text("SELECT author_id, caption FROM posts WHERE id = 1")).one()
        comment_row = connection.execute(text("SELECT post_id, author_id, body FROM comments WHERE id = 1")).one()
        like_row = connection.execute(text("SELECT user_id, post_id FROM likes WHERE id = 1")).one()
        follow_row = connection.execute(text("SELECT follower_id, followed_id, state FROM follows WHERE id = 1")).one()
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    engine.dispose()

    assert [(row.id, row.username, row.is_test_account, row.is_private, row.comment_permission) for row in user_rows] == [
        (1, "legacy_owner", 0, 1, "followers"),
        (2, "legacy_follower", 0, 1, "followers"),
    ]
    assert tuple(post_row) == (1, "Existing caption")
    assert tuple(comment_row) == (1, 2, "Existing comment")
    assert tuple(like_row) == (2, 1)
    assert tuple(follow_row) == (2, 1, "accepted")
    assert revision == "c42ef8610a97"
    assert "notifications" in __import__("sqlalchemy").inspect(engine).get_table_names()
