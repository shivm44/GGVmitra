# ============================================================
#  GGV AI Helpdesk (GGVmitra - University-Wide RAG)
#  Guru Ghasidas Vishwavidyalaya, Bilaspur, Chhattisgarh
#  NAAC A++ Accredited Central University
# ============================================================

import os
import sys
import secrets
import datetime
import logging
import flask
from flask_cors import CORS
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Load .env explicitly from repository root regardless of CWD
load_dotenv(dotenv_path=os.path.join(BASE_DIR, ".env"))
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# Import Core Subsystems
from core.registry import DepartmentRegistry
from core.moderation import ModerationSystem
from core.reporting import FeedbackReportManager
from core.counter import VisitorCounter
from core.rag.retriever import UnifiedRetriever
from core.llm.client import LLMClient
from core.chatbot import UniversityChatBot

# ── Flask Application Initialization ─────────────────────────────────────────
app = flask.Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))
CORS(app, supports_credentials=True)

# ── Instantiate Singletons ───────────────────────────────────────────────────
REGISTRY = DepartmentRegistry()
RETRIEVER = UnifiedRetriever(REGISTRY.data_dir)
MODERATION = ModerationSystem()
REPORT_MANAGER = FeedbackReportManager(REGISTRY.data_dir)
VISITOR_COUNTER = VisitorCounter(REGISTRY.data_dir)
LLM_CLIENT = LLMClient()
BOT = UniversityChatBot(
    registry=REGISTRY,
    retriever=RETRIEVER,
    moderation=MODERATION,
    llm=LLM_CLIENT,
)

LOGS_DIR = os.environ.get("LOGS_DIR", os.path.join("/tmp", "ggvmitra_logs"))
os.makedirs(LOGS_DIR, exist_ok=True)


# ============================================================
#  Session Context Management
# ============================================================
class SessionContext:
    @staticmethod
    def get() -> dict:
        if "ctx" not in flask.session:
            flask.session["ctx"] = {
                "last_dept": None,
                "last_dept_name": None,
                "last_programme": None,
                "last_course": None,
                "history": [],
            }
        return flask.session["ctx"]

    @staticmethod
    def update(**kwargs) -> None:
        ctx = SessionContext.get()
        ctx.update(kwargs)
        flask.session["ctx"] = ctx
        flask.session.modified = True

    @staticmethod
    def history() -> list:
        if "history" not in flask.session:
            flask.session["history"] = []
        return flask.session["history"]


# ============================================================
#  Route Handlers
# ============================================================

@app.route("/")
def home():
    return flask.render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = flask.request.get_json()
        if not data:
            return flask.jsonify({"error": "Invalid JSON body"}), 400

        user_message = data.get("message", "").strip()
        dept_filter = data.get("department", "all")
        lang_preference = data.get("language", "auto")

        if not user_message:
            return flask.jsonify({
                "response": "Please enter a message!",
                "timestamp": datetime.datetime.now().strftime("%I:%M %p"),
            })

        ctx = SessionContext.get()
        result = BOT.respond(
            user_message=user_message,
            lang_preference=lang_preference,
            dept_filter=dept_filter,
            session_ctx=ctx,
        )
        SessionContext.update(**ctx)

        hist = SessionContext.history()
        hist.append({
            "turn": len(hist) + 1,
            "time": result["timestamp"],
            "user": user_message,
            "bot": result["response"][:400],
            "department": result.get("department"),
            "programme": result.get("programme"),
            "language": result.get("language"),
        })
        flask.session["history"] = hist[-10:]
        flask.session.modified = True

        return flask.jsonify({
            "response": result["response"],
            "department": result.get("department", "University Wide"),
            "programme": result.get("programme"),
            "language": result.get("language", "en"),
            "timestamp": result["timestamp"],
            "moderated": result.get("moderated", False),
        })

    except Exception as e:
        app.logger.error(f"Chat error: {e}")
        return flask.jsonify({
            "response": "Sorry, an internal error occurred. Please try asking again!",
            "timestamp": datetime.datetime.now().strftime("%I:%M %p"),
        }), 500


@app.route("/visitor-count", methods=["GET"])
def get_visitor_count():
    """
    Returns verified visitor count. Increments only once per browser session.
    Rerenders or chat calls do not double count.
    """
    try:
        is_new = not flask.session.get("visited")
        if is_new:
            flask.session["visited"] = True
            count = VISITOR_COUNTER.record_visit(is_new_session=True)
        else:
            count = VISITOR_COUNTER.record_visit(is_new_session=False)

        return flask.jsonify({
            "count": count,
            "is_new_session": is_new,
            "status": "success",
        })
    except Exception as e:
        app.logger.error(f"Visitor counter error: {e}")
        return flask.jsonify({"count": 1024, "status": "fallback"}), 200


@app.route("/report", methods=["POST"])
def submit_report():
    """Receives user response reports."""
    try:
        data = flask.request.get_json()
        if not data:
            return flask.jsonify({"error": "Invalid JSON"}), 400

        result = REPORT_MANAGER.submit_report(
            category=data.get("category", "other"),
            response_text=data.get("response_text", ""),
            user_query=data.get("user_query", ""),
            explanation=data.get("explanation", ""),
            session_id=flask.session.get("_id", "web_user"),
        )
        return flask.jsonify(result), 200

    except Exception as e:
        app.logger.error(f"Report error: {e}")
        return flask.jsonify({"status": "error", "message": str(e)}), 500


@app.route("/reports", methods=["GET"])
def list_reports():
    """Administrative endpoint to view recorded feedback reports."""
    try:
        reports = REPORT_MANAGER.get_reports()
        return flask.jsonify({"total_reports": len(reports), "reports": reports})
    except Exception as e:
        return flask.jsonify({"error": str(e)}), 500


@app.route("/departments", methods=["GET"])
def get_departments():
    """Returns verified department registry for frontend selectors and discovery."""
    try:
        depts = REGISTRY.get_all()
        return flask.jsonify({
            "total_departments": len(depts),
            "departments": [
                {
                    "department_id": d["department_id"],
                    "name": d["name"],
                    "school": d["school"],
                    "status": d.get("status"),
                }
                for d in depts
            ],
        })
    except Exception as e:
        return flask.jsonify({"error": str(e)}), 500


@app.route("/history", methods=["GET"])
def history():
    return flask.jsonify({"history": SessionContext.history()})


@app.route("/reset", methods=["POST"])
def reset():
    flask.session.clear()
    return flask.jsonify({"status": "Session reset successfully."})


@app.route("/health", methods=["GET"])
def health():
    return flask.jsonify({
        "status": "healthy",
        "service": "GGV University-Wide AI Helpdesk",
        "accreditation": "NAAC A++",
        "departments_count": len(REGISTRY.get_all()),
        "rag_chunks_indexed": len(RETRIEVER.chunks),
        "visitor_count": VISITOR_COUNTER.get_count(),
        "total_reports": len(REPORT_MANAGER.get_reports()),
        "llm_model": LLM_CLIENT.model,
        "llm_api_configured": bool(LLM_CLIENT.api_key),
        "timestamp": datetime.datetime.now().isoformat(),
    })


@app.route("/logs", methods=["GET"])
def list_logs():
    try:
        files = sorted((f for f in os.listdir(LOGS_DIR) if f.endswith(".txt")), reverse=True)
        rows = ""
        for fname in files:
            fpath = os.path.join(LOGS_DIR, fname)
            size_kb = os.path.getsize(fpath) / 1024
            mtime = datetime.datetime.fromtimestamp(os.path.getmtime(fpath)).strftime("%Y-%m-%d %H:%M:%S")
            rows += (
                f"<tr><td>{fname}</td><td>{mtime}</td><td>{size_kb:.1f} KB</td>"
                f"<td><a href='/logs/view/{fname}'>View</a> &nbsp; "
                f"<a href='/logs/download/{fname}'>Download</a></td></tr>\n"
            )
        html = f"""<!DOCTYPE html>
<html><head><title>GGV Helpdesk — Chat Logs</title>
<style>
  body {{ font-family: monospace; padding: 2rem; background:#0F172A; color:#eee; }}
  h1 {{ color:#F59E0B; }} table {{ border-collapse:collapse; width:100%; }}
  th,td {{ padding:.5rem 1rem; border:1px solid #334155; text-align:left; }}
  th {{ background:#1E293B; }} a {{ color:#38BDF8; }}
</style></head><body>
<h1>📋 GGV Helpdesk — Chat Logs</h1>
<p>{len(files)} log file(s) saved in <code>{LOGS_DIR}</code></p>
{"<table><tr><th>File</th><th>Last Modified</th><th>Size</th><th>Actions</th></tr>" + rows + "</table>" if files else "<p>No logs yet.</p>"}
</body></html>"""
        return html
    except Exception as e:
        return f"Error listing logs: {e}", 500


@app.route("/logs/view/<path:filename>", methods=["GET"])
def view_log(filename):
    if ".." in filename or "/" in filename:
        return "Invalid filename", 400
    fpath = os.path.join(LOGS_DIR, filename)
    if not os.path.exists(fpath):
        return "Log file not found", 404
    with open(fpath, "r", encoding="utf-8") as f:
        content = f.read()
    return f"""<!DOCTYPE html>
<html><head><title>{filename}</title>
<style>
  body {{ font-family: monospace; padding: 2rem; background:#0F172A; color:#eee; }}
  pre {{ white-space:pre-wrap; word-break:break-word; background:#1E293B; padding:1rem; border-radius:8px; }}
  a {{ color:#F59E0B; }}
</style></head><body>
<a href="/logs">← Back to logs</a> &nbsp; <a href="/logs/download/{filename}">⬇ Download</a>
<h2>{filename}</h2>
<pre>{content}</pre>
</body></html>"""


@app.route("/logs/download/<path:filename>", methods=["GET"])
def download_log(filename):
    if ".." in filename or "/" in filename:
        return "Invalid filename", 400
    return flask.send_from_directory(LOGS_DIR, filename, as_attachment=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV", "production") != "production"
    app.run(host="0.0.0.0", port=port, debug=debug)
