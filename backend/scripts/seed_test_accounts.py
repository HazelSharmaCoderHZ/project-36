"""Seed a dedicated, migrated, ignored local database with fictional test accounts."""

import argparse
import json
import os
import sys
from getpass import getpass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "data" / "demo_accounts.json"


def image_bytes(color: tuple[int, int, int], initials: str, *, avatar: bool) -> bytes:
    from io import BytesIO

    image = Image.new("RGB", (384, 384), tuple(int(channel * 0.48 + 130) for channel in color))
    draw = ImageDraw.Draw(image)
    if avatar:
        margin = 22
        draw.ellipse((margin, margin, 384 - margin, 384 - margin), fill=color)
        font = ImageFont.load_default(size=84)
        box = draw.textbbox((0, 0), initials, font=font)
        x = (384 - (box[2] - box[0])) / 2
        y = (384 - (box[3] - box[1])) / 2 - box[1]
        draw.text((x, y), initials, font=font, fill="white")
    else:
        draw.ellipse((32, 34, 240, 242), fill=tuple(min(c + 30, 255) for c in color))
        draw.rounded_rectangle((164, 176, 353, 348), radius=18, fill=tuple(max(c - 26, 0) for c in color))
        draw.arc((70, 214, 314, 430), start=190, end=344, fill=(250, 248, 244), width=8)
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    image.close()
    return output.getvalue()


def resolve_data_path(value: str, label: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path = path.resolve()
    allowed = (PROJECT_ROOT / "data").resolve()
    if not path.is_relative_to(allowed):
        raise SystemExit(f"{label} must be inside {allowed}.")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, help="Explicit migrated test database under data/; filename must contain 'test'.")
    parser.add_argument("--uploads", required=True, help="Separate ignored test upload directory under data/; name must contain 'test'.")
    parser.add_argument("--confirm-isolated-test-db", action="store_true", help="Confirm that this is a disposable isolated test database.")
    args = parser.parse_args()
    if os.getenv("APP_ENV", "").casefold() not in {"development", "test"}:
        raise SystemExit("Refusing to seed: APP_ENV must be development or test.")
    if os.getenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "false").casefold() != "true":
        raise SystemExit("Set VIBLY_ENABLE_LOCAL_TEST_SEARCH=true explicitly before seeding.")
    if not args.confirm_isolated_test_db:
        raise SystemExit("Pass --confirm-isolated-test-db to confirm this is a disposable test database.")

    database_path = resolve_data_path(args.database, "Database path")
    upload_path = resolve_data_path(args.uploads, "Upload path")
    if database_path == (PROJECT_ROOT / "data" / "vibly.db").resolve() or "test" not in database_path.name.casefold():
        raise SystemExit("Database filename must contain 'test' and cannot be the default application database.")
    if database_path.suffix.casefold() not in {".db", ".sqlite", ".sqlite3"}:
        raise SystemExit("Test database must use a .db, .sqlite, or .sqlite3 extension.")
    if "test" not in upload_path.name.casefold() or upload_path == database_path:
        raise SystemExit("Upload directory name must contain 'test' and be separate from the database file.")
    if not database_path.is_file():
        raise SystemExit("Test database does not exist. Apply Alembic migrations to it first.")

    os.environ["DATABASE_PATH"] = str(database_path)
    os.environ["VIBLY_UPLOAD_DIR"] = str(upload_path)
    from backend.auth.security import hash_password
    from backend.database.config import create_database_engine
    from backend.models import Comment, Follow, Post, User
    from backend.profiles.storage import remove_stored_image, sanitize_image, store_image

    engine = create_database_engine()
    created_files: list[tuple[str, str]] = []
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        if "alembic_version" not in inspect(engine).get_table_names():
            raise SystemExit("Test database has no Alembic version table. Apply migrations first.")
        with engine.connect() as connection:
            current_revision = connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one_or_none()
        if current_revision is None:
            raise SystemExit("Test database has no current Alembic revision.")
        expected_revision = ScriptDirectory.from_config(Config(str(PROJECT_ROOT / "alembic.ini"))).get_current_head()
        if current_revision != expected_revision:
            raise SystemExit("Test database is not at the latest Alembic revision. Run `python -m alembic upgrade head` first.")

        with Session() as db:
            records = json.loads(DATA_PATH.read_text(encoding="utf-8"))["accounts"]
            usernames = [record["username"] for record in records]
            existing = {user.username: user for user in db.scalars(select(User).where(User.username.in_(usernames))).all()}
            conflicts = [username for username, user in existing.items() if not user.is_test_account]
            if conflicts:
                raise SystemExit("Refusing to overwrite non-test accounts: " + ", ".join(conflicts))
            missing = [record for record in records if record["username"] not in existing]
            password_hash = None
            if missing:
                password = getpass("Set a test-only password for all seeded accounts (minimum 12 characters): ")
                confirm = getpass("Confirm test-only password: ")
                if password != confirm or len(password) < 12:
                    raise SystemExit("Passwords must match and contain at least 12 characters.")
                password_hash = hash_password(password)

            users = {}
            for record in records:
                user = existing.get(record["username"])
                if user is None:
                    user = User(
                        username=record["username"],
                        email=f"{record['username']}@vibly.invalid.test",
                        password_hash=password_hash,
                        display_name=record["name"],
                        bio=record["bio"],
                        is_test_account=True,
                    )
                    db.add(user)
                    db.flush()
                users[record["username"]] = user
                initials = "".join(part[0] for part in record["name"].split()[:2]).upper()
                color = tuple(record["color"])
                if not user.avatar_path:
                    data, suffix, _ = sanitize_image(image_bytes(color, initials, avatar=True))
                    filename = store_image(data, suffix, category="profile")
                    created_files.append((filename, "profile"))
                    user.avatar_path = filename
                if not db.scalar(select(Post.id).where(Post.author_id == user.id)):
                    data, suffix, _ = sanitize_image(image_bytes(color, initials, avatar=False))
                    filename = store_image(data, suffix, category="post")
                    created_files.append((filename, "post"))
                    db.add(Post(author_id=user.id, image_path=filename, caption=record["caption"]))
                db.flush()

            ordered_users = [users[record["username"]] for record in records]
            for index, user in enumerate(ordered_users):
                next_user = ordered_users[(index + 1) % len(ordered_users)]
                relation = db.scalar(select(Follow).where(Follow.follower_id == user.id, Follow.followed_id == next_user.id))
                if relation is None:
                    db.add(Follow(follower_id=user.id, followed_id=next_user.id, state="accepted"))
                post = db.scalar(select(Post).where(Post.author_id == user.id).order_by(Post.id).limit(1))
                if post and not db.scalar(select(Comment.id).where(Comment.post_id == post.id)):
                    comment_author = ordered_users[(index + 2) % len(ordered_users)]
                    comment_text = records[(index + 2) % len(records)]["comments"][index % 2]
                    db.add(Comment(post_id=post.id, author_id=comment_author.id, body=comment_text))
            db.commit()
        print(f"Seeded {len(records)} fictional test accounts in {database_path}.")
        print(f"Generated image files are isolated under {upload_path}.")
        return 0
    except BaseException:
        with Session() as db:
            db.rollback()
        for filename, category in created_files:
            remove_stored_image(filename, category=category)
        raise
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
