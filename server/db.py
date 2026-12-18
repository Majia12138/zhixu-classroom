"""Persistent course data. SQLite for local trials, PostgreSQL via DATABASE_URL."""

import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import JSON, Index, Text, create_engine, event
from sqlalchemy import Boolean as B
from sqlalchemy import Column as C
from sqlalchemy import ForeignKey as FK
from sqlalchemy import Integer as I
from sqlalchemy import String as S
from sqlalchemy import UniqueConstraint as Unique
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(
    os.getenv(
        "DATA_DIR",
        ROOT / ("data" if os.getenv("DEMO", "1") == "1" else "data-production"),
    )
)
DATA.mkdir(parents=True, exist_ok=True)
TZ = ZoneInfo("Asia/Shanghai")


def now():
    return int(datetime.now(TZ).timestamp())


engine = create_engine(
    os.getenv("DATABASE_URL", f"sqlite:///{(DATA / 'course.db').as_posix()}"),
    pool_pre_ping=True,
)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("PRAGMA journal_mode=WAL")


Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def pk():
    return C(I, primary_key=True)


def ref(name, nullable=False):
    return C(I, FK(name + ".id"), nullable=nullable)


def stamp():
    return C(I, default=now, nullable=False)


class Account(Base):
    __tablename__ = "account"
    id = pk()
    name = C(S(50), nullable=False)
    role = C(S(12), nullable=False)
    password_hash = C(Text)
    active = C(B, default=True)
    rev = C(I, default=0)


class Identifier(Base):
    __tablename__ = "login_identifier"
    id = pk()
    uid = ref("account")
    kind = C(S(12))
    value = C(S(80), nullable=False, unique=True)
    __table_args__ = (Unique("uid", "kind"),)


class Ticket(Base):
    __tablename__ = "auth_session"
    id = pk()
    uid = ref("account")
    digest = C(S(64), unique=True)
    csrf = C(S(64))
    expires = C(I)
    rev = C(I)


class Code(Base):
    __tablename__ = "one_time_code"
    id = pk()
    uid = ref("account")
    purpose = C(S(12))
    digest = C(S(64))
    expires = C(I)
    __table_args__ = (Unique("uid", "purpose"),)


class Course(Base):
    __tablename__ = "course"
    id = pk()
    title = C(S(100))
    code = C(S(32), unique=True)
    credits = C(I)
    hours = C(I)


class Group(Base):
    __tablename__ = "classroom"
    id = pk()
    course = ref("course")
    teacher = ref("account")
    name = C(S(80), unique=True)
    invite = C(S(20), unique=True)
    term = C(S(50))
    graph = C(JSON)
    archived = C(B, default=False)


class Member(Base):
    __tablename__ = "member"
    id = pk()
    cid = ref("classroom")
    uid = ref("account")
    goal = C(S(40))
    diagnosis = C(JSON)
    goal_rev = C(I, default=0)
    joined = C(B, default=False)
    __table_args__ = (Unique("cid", "uid"),)


class Resource(Base):
    __tablename__ = "asset"
    id = pk()
    cid = ref("classroom")
    node = C(S(40))
    title = C(S(120))
    body = C(Text)
    file = C(S(150))
    author = ref("account")
    created = stamp()


class Position(Base):
    __tablename__ = "reading_position"
    id = pk()
    member = ref("member")
    asset = ref("asset")
    page = C(I, default=1)
    rev = C(I, default=0)
    done = C(B, default=False)
    segments = C(JSON)
    __table_args__ = (Unique("member", "asset"),)


class Task(Base):
    __tablename__ = "task"
    id = pk()
    cid = ref("classroom")
    title = C(S(120))
    kind = C(S(30))
    questions = C(JSON)
    instructions = C(Text)
    deadline = C(I)
    opens = stamp()
    retry = C(B, default=False)
    created = stamp()


class Assigned(Base):
    __tablename__ = "assignment"
    id = pk()
    task = ref("task")
    uid = ref("account")
    draft = C(JSON)
    __table_args__ = (Unique("task", "uid"),)


class Submission(Base):
    __tablename__ = "submission"
    id = pk()
    assigned = ref("assignment")
    version = C(I)
    answers = C(JSON)
    attachment = C(S(150))
    created = stamp()
    __table_args__ = (Unique("assigned", "version"),)


class Grade(Base):
    __tablename__ = "grade"
    id = pk()
    submission = ref("submission")
    scores = C(JSON)
    note = C(Text)
    author = ref("account")
    created = stamp()


class Lesson(Base):
    __tablename__ = "lesson"
    id = pk()
    cid = ref("classroom")
    title = C(S(100))
    opened = stamp()
    sign_until = C(I)
    closed = C(I)
    page = C(I, default=1)
    asset = ref("asset", True)
    round_no = C(I, default=1)


class LessonPass(Base):
    __tablename__ = "lesson_pass"
    lesson = C(I, FK("lesson.id"), primary_key=True)
    code = C(S(12), nullable=False)


class LessonBoard(Base):
    __tablename__ = "lesson_board"
    lesson = C(I, FK("lesson.id"), primary_key=True)
    state = C(JSON, nullable=False)


class LessonPoll(Base):
    __tablename__ = "lesson_poll"
    id = pk()
    lesson = ref("lesson")
    question = C(S(160), nullable=False)
    options = C(JSON, nullable=False)
    votes = C(JSON, nullable=False)
    ended = C(I, default=0)


class SlideDeck(Base):
    __tablename__ = "slide_deck"
    asset = C(I, FK("asset.id"), primary_key=True)
    pages = C(JSON, nullable=False)


class Attendance(Base):
    __tablename__ = "attendance"
    id = pk()
    lesson = ref("lesson")
    uid = ref("account")
    created = stamp()
    __table_args__ = (Unique("lesson", "uid"),)


class Activity(Base):
    __tablename__ = "activity"
    id = pk()
    lesson = ref("lesson")
    mode = C(S(20))
    prompt = C(Text)
    winner = ref("account", True)
    round_no = C(I)
    ends = C(I)
    created = stamp()


class Thread(Base):
    __tablename__ = "thread"
    id = pk()
    cid = ref("classroom")
    owner = ref("account")
    scope = C(S(16))
    lesson = ref("lesson", True)
    context = C(S(180))
    resolved = C(B, default=False)
    closed = C(B, default=False)
    pinned = C(B, default=False)
    created = stamp()


class Message(Base):
    __tablename__ = "message"
    id = pk()
    thread = ref("thread")
    uid = ref("account")
    text = C(Text)
    ai = C(B, default=False)
    created = stamp()


class Receipt(Base):
    __tablename__ = "receipt"
    id = pk()
    thread = ref("thread")
    uid = ref("account")
    last = ref("message")
    __table_args__ = (Unique("thread", "uid"),)


class Report(Base):
    __tablename__ = "weekly_report"
    id = pk()
    cid = ref("classroom")
    uid = ref("account")
    week = C(S(10))
    body = C(JSON)
    __table_args__ = (Unique("cid", "uid", "week"),)


class Audit(Base):
    __tablename__ = "audit"
    id = pk()
    uid = ref("account")
    kind = C(S(40))
    target = C(S(80))
    created = stamp()


class RequestLog(Base):
    __tablename__ = "request_log"
    id = pk()
    uid = ref("account")
    cid = ref("classroom")
    key = C(S(100))
    digest = C(S(64))
    response = C(JSON)
    __table_args__ = (Unique("uid", "cid", "key"),)


class SlideMark(Base):
    """Each student may flag and/or bookmark a slide once per lesson."""

    __tablename__ = "slide_mark"
    id = pk()
    lesson = ref("lesson")
    uid = ref("account")
    page = C(I, nullable=False)
    puzzled = C(B, default=False)
    saved = C(B, default=False)
    __table_args__ = (Unique("lesson", "uid", "page"),)


class Notice(Base):
    """Durable personal inbox. Unread status is shared across devices."""

    __tablename__ = "notice"
    id = pk()
    cid = ref("classroom")
    uid = ref("account")
    label = C(S(160), nullable=False)
    kind = C(S(20), nullable=False)
    target = C(I, nullable=False)
    opens = stamp()
    read_at = C(I)
    __table_args__ = (Index("notice_recipient", "cid", "uid", "opens"),)
