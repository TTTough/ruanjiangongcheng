"""HTTP 服务：把 M1—M4 串起来，提供 Web 页面与 JSON 接口。

启动：
    python -m src.seed      # 准备演示数据（只需一次）
    python -m src.server    # 启动服务，默认 http://127.0.0.1:8000
"""
import json
import os
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from src.common.db import connect
from src.governance import audit as gov_audit
from src.governance import auth as gov_auth
from src.governance import params as gov_params
from src.governance import stats as gov_stats
from src.kb import service as kb_service
from src.qa import pipeline

WEB_DIR = Path(__file__).resolve().parent / "web"
SESSIONS = {}  # token -> user dict


class Handler(BaseHTTPRequestHandler):
    server_version = "CourseQA/1.0"

    # ---------- 基础工具 ----------

    def log_message(self, fmt, *args):
        pass  # 不打印每条请求

    def _ok(self, data=None):
        self._json({"code": 0, "message": "ok", "data": data})

    def _err(self, message, status=400):
        self._json({"code": status, "message": message, "data": None}, status)

    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, ctype):
        try:
            body = path.read_bytes()
        except FileNotFoundError:
            return self._err("文件不存在", 404)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _user(self):
        token = self.headers.get("X-Token") or ""
        return SESSIONS.get(token)

    def _require(self, roles=None):
        user = self._user()
        if user is None:
            self._err("未登录或会话已过期", 401)
            return None
        if roles and user["role"] not in roles:
            self._err("无权执行该操作", 403)
            return None
        return user

    def _citations(self, conn, qa_id):
        rows = conn.execute(
            "SELECT c.seq AS seq, c.chunk_id AS chunk_id, ch.content AS excerpt, "
            "ch.page_no AS page_no, m.filename AS material_name "
            "FROM citations c JOIN chunks ch ON ch.id = c.chunk_id "
            "JOIN materials m ON m.id = ch.material_id "
            "WHERE c.qa_id = ? ORDER BY c.seq",
            (qa_id,),
        ).fetchall()
        return [
            {"seq": r["seq"], "chunk_id": r["chunk_id"], "material_name": r["material_name"],
             "page_no": r["page_no"], "excerpt": (r["excerpt"] or "")[:120]}
            for r in rows
        ]

    def _course_list(self, conn, user):
        if user["role"] == "admin":
            rows = conn.execute("SELECT * FROM courses ORDER BY id").fetchall()
        elif user["role"] == "teacher":
            rows = conn.execute(
                "SELECT * FROM courses WHERE teacher_id = ? OR id IN "
                "(SELECT course_id FROM course_members WHERE user_id = ?) ORDER BY id",
                (user["id"], user["id"]),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT c.* FROM courses c JOIN course_members cm ON cm.course_id = c.id "
                "WHERE cm.user_id = ? ORDER BY c.id",
                (user["id"],),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "code": r["code"],
                "name": r["name"],
                "kb_status": r["kb_status"],
            }
            for r in rows
        ]

    # ---------- GET ----------

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            return self._file(WEB_DIR / "index.html", "text/html; charset=utf-8")

        if path == "/api/me":
            user = self._require()
            return self._ok(user) if user else None

        conn = connect()
        try:
            if path == "/api/courses":
                user = self._require()
                if not user:
                    return
                return self._ok(self._course_list(conn, user))

            if path == "/api/history":
                user = self._require()
                if not user:
                    return
                course_id = qs.get("course_id", [None])[0]
                sql = "SELECT id, question, answer, status, created_at FROM qa_records WHERE user_id = ?"
                args = [user["id"]]
                if course_id:
                    sql += " AND course_id = ?"
                    args.append(int(course_id))
                sql += " ORDER BY id DESC LIMIT 20"
                rows = conn.execute(sql, args).fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    item["citations"] = self._citations(conn, r["id"])
                    out.append(item)
                return self._ok(out)

            if path == "/api/conversations":
                user = self._require()
                if not user:
                    return
                rows = conn.execute(
                    "SELECT id, title, course_id, updated_at FROM conversations "
                    "WHERE user_id = ? ORDER BY id DESC LIMIT 30",
                    (user["id"],),
                ).fetchall()
                return self._ok([dict(r) for r in rows])

            if path.startswith("/api/conversations/"):
                user = self._require()
                if not user:
                    return
                try:
                    cid = int(path.rsplit("/", 1)[-1])
                except ValueError:
                    return self._err("会话编号无效")
                conv = conn.execute(
                    "SELECT * FROM conversations WHERE id = ? AND user_id = ?", (cid, user["id"])
                ).fetchone()
                if conv is None:
                    return self._err("会话不存在", 404)
                rows = conn.execute(
                    "SELECT id, question, answer, status, created_at FROM qa_records "
                    "WHERE conversation_id = ? ORDER BY id", (cid,),
                ).fetchall()
                msgs = []
                for r in rows:
                    item = dict(r)
                    item["citations"] = self._citations(conn, r["id"])
                    msgs.append(item)
                return self._ok({
                    "id": conv["id"], "title": conv["title"],
                    "course_id": conv["course_id"], "messages": msgs,
                })

            if path == "/api/stats":
                user = self._require(["teacher", "admin"])
                if not user:
                    return
                course_id = qs.get("course_id", [None])[0]
                if not course_id:
                    return self._err("缺少 course_id")
                course_id = int(course_id)
                total = conn.execute(
                    "SELECT COUNT(*) AS c FROM qa_records WHERE course_id = ?", (course_id,)
                ).fetchone()["c"]
                refused = conn.execute(
                    "SELECT COUNT(*) AS c FROM qa_records WHERE course_id = ? AND status = '已拒答'",
                    (course_id,),
                ).fetchone()["c"]
                return self._ok({
                    "unanswered": gov_stats.unanswered(conn, course_id, limit=50),
                    "feedback": gov_stats.feedback_summary(conn, course_id),
                    "total": total,
                    "refused": refused,
                    "daily": gov_stats.daily_counts(conn, course_id) if hasattr(gov_stats, "daily_counts") else [],
                })

            if path == "/api/params":
                user = self._require()
                if not user:
                    return
                return self._ok(gov_params.list_params(conn))

            if path == "/api/logs":
                user = self._require(["admin"])
                if not user:
                    return
                return self._ok(gov_audit.query(conn, limit=60))

            self._err("接口不存在", 404)
        finally:
            conn.close()

    # ---------- POST ----------

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._read_json()
        conn = connect()
        try:
            if path == "/api/login":
                try:
                    user = gov_auth.authenticate(conn, body.get("username", ""), body.get("password", ""))
                except gov_auth.AuthError as exc:
                    return self._err(str(exc), 401)
                token = secrets.token_hex(16)
                SESSIONS[token] = user
                return self._ok({"token": token, "user": user})

            if path == "/api/ask":
                user = self._require()
                if not user:
                    return
                course_id = int(body.get("course_id", 0))
                try:
                    result = pipeline.ask(conn, user["id"], course_id, body.get("question", ""))
                except pipeline.QaError as exc:
                    return self._err(str(exc))

                conv_id = body.get("conversation_id")
                if conv_id:
                    conv = conn.execute(
                        "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
                        (conv_id, user["id"]),
                    ).fetchone()
                    if conv is None:
                        conv_id = None
                if not conv_id:
                    title = (body.get("question") or "").strip()[:30] or "新对话"
                    conv_id = conn.execute(
                        "INSERT INTO conversations(user_id, course_id, title) VALUES (?, ?, ?)",
                        (user["id"], course_id, title),
                    ).lastrowid
                conn.execute(
                    "UPDATE qa_records SET conversation_id = ? WHERE id = ?",
                    (conv_id, result["qa_id"]),
                )
                conn.execute(
                    "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (conv_id,),
                )
                conn.commit()
                result["conversation_id"] = conv_id
                return self._ok(result)

            if path == "/api/feedback":
                user = self._require()
                if not user:
                    return
                try:
                    fb_id = gov_stats.submit_feedback(
                        conn,
                        int(body.get("qa_id", 0)),
                        user["id"],
                        body.get("fb_type", ""),
                        citation_id=body.get("citation_id"),
                        note=body.get("note", ""),
                    )
                except ValueError as exc:
                    return self._err(str(exc))
                return self._ok({"feedback_id": fb_id})

            if path == "/api/params":
                user = self._require(["admin"])
                if not user:
                    return
                try:
                    gov_params.set_param(
                        conn,
                        body.get("key", ""),
                        body.get("value", ""),
                        actor_id=user["id"],
                        role=user["role"],
                    )
                except gov_params.ParamError as exc:
                    return self._err(str(exc))
                return self._ok({"saved": True})

            if path == "/api/logout":
                token = self.headers.get("X-Token") or ""
                SESSIONS.pop(token, None)
                return self._ok({"logged_out": True})

            self._err("接口不存在", 404)
        finally:
            conn.close()


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("CourseQA 服务已启动：http://127.0.0.1:%d" % port)
    print("演示账号：teacher1 / 123456（教师）  student1 / 123456（学生）  admin / 123456（管理员）")
    print("按 Ctrl+C 停止")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
