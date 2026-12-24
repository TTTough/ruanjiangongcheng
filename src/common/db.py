"""公共数据库层：建立表结构、提供连接（SQLite，无需外部服务）。"""
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "app.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('student','teacher','assistant','admin')),
  display_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS courses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  teacher_id INTEGER,
  status TEXT NOT NULL DEFAULT '启用',
  kb_status TEXT NOT NULL DEFAULT '停用'
);

CREATE TABLE IF NOT EXISTS course_members (
  course_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  PRIMARY KEY (course_id, user_id)
);

CREATE TABLE IF NOT EXISTS materials (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_id INTEGER NOT NULL,
  filename TEXT NOT NULL,
  file_type TEXT NOT NULL,
  uploader_id INTEGER,
  size INTEGER DEFAULT 0,
  parse_status TEXT NOT NULL DEFAULT '待解析',
  page_count INTEGER DEFAULT 0,
  content_path TEXT
);

CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  material_id INTEGER NOT NULL,
  seq INTEGER NOT NULL,
  content TEXT NOT NULL,
  page_no INTEGER DEFAULT 1,
  char_len INTEGER DEFAULT 0,
  indexed INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chunk_terms (
  chunk_id INTEGER NOT NULL,
  term TEXT NOT NULL,
  tf INTEGER NOT NULL,
  PRIMARY KEY (chunk_id, term)
);

CREATE TABLE IF NOT EXISTS conversations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  course_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS qa_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  question TEXT NOT NULL,
  answer TEXT,
  status TEXT NOT NULL DEFAULT '已提交',
  elapsed_ms INTEGER DEFAULT 0,
  conversation_id INTEGER,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS citations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  qa_id INTEGER NOT NULL,
  chunk_id INTEGER NOT NULL,
  seq INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS feedbacks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  qa_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  fb_type TEXT NOT NULL,
  citation_id INTEGER,
  note TEXT,
  status TEXT NOT NULL DEFAULT '待处理',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS params (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  min_value REAL,
  max_value REAL,
  description TEXT,
  updated_by INTEGER,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id INTEGER,
  role TEXT,
  action TEXT NOT NULL,
  target TEXT,
  detail TEXT,
  before_val TEXT,
  after_val TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def _ensure_columns(conn):
    """旧数据库的字段补齐（qa_records.conversation_id 为后加字段）。"""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(qa_records)")}
    if "conversation_id" not in cols:
        conn.execute("ALTER TABLE qa_records ADD COLUMN conversation_id INTEGER")
        conn.commit()


def connect(db_path=None):
    """打开数据库并确保表结构存在。db_path 传 ':memory:' 用于测试。"""
    path = db_path if db_path not in (None, "") else DEFAULT_DB_PATH
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _ensure_columns(conn)
    return conn
