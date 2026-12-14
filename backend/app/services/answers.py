"""One single-turn answer per search. Never hold a DB lock during inference."""
from app.core.config import get_settings
from app.core.db import read_connection, transaction
from app.core.errors import BusinessError
from app.models.answer import generate
from app.services import retrieval
from app.retrieval.search import LOCAL_MAX_DISTANCE

INSUFFICIENT = "当前资料不足以回答这个问题，请换个问法或补充相关资料后重新提问。"


def visible_search(cursor, user, course_id, request_id):
    # 阅读提示：和选退课、替换资料使用相同的课程行锁。重新核对全部上下文，包括未标注的片段。
    retrieval.access(cursor, user, course_id)
    cursor.execute("SELECT * FROM retrieval_requests WHERE id=%s AND user_id=%s AND course_id=%s FOR UPDATE",
                   (request_id, user["id"], course_id))
    row = cursor.fetchone()
    if not row or row["status"] != "SUCCEEDED":
        raise BusinessError(409, "SEARCH_NOT_READY", "请先完成资料检索")
    return row, retrieval.present(cursor, row, user)


def message(cursor, user, search):
    cursor.execute("""SELECT m.id,m.status,m.answer,m.model_version,m.generation_ms,f.rating,
                       TIMESTAMPDIFF(SECOND,m.created_at,UTC_TIMESTAMP()) AS age_seconds
                       FROM qa_sessions s JOIN qa_messages m ON m.session_id=s.id
                       LEFT JOIN answer_feedback f ON f.message_id=m.id
                       WHERE s.user_id=%s AND s.course_id=%s AND m.request_key=%s""",
                   (user["id"], search["course_id"], search["request_key"]))
    return cursor.fetchone()


def output(cursor, row, found):
    if not row:
        raise BusinessError(404, "NO_ANSWER", "找不到这条问答")
    if row["status"] == "PROCESSING" and row["age_seconds"] >= 180:
        cursor.execute("""UPDATE qa_messages SET status='FAILED',error_code='ANSWER_TIMEOUT',
                          completed_at=UTC_TIMESTAMP(6) WHERE id=%s AND status='PROCESSING'""", (row["id"],))
        row["status"] = "FAILED"
    cursor.execute("""SELECT retrieval_rank FROM answer_evidence WHERE message_id=%s
                      AND citation_number IS NOT NULL ORDER BY retrieval_rank""", (row["id"],))
    return {**row, "search": found, "sources": [r["retrieval_rank"] for r in cursor.fetchall()],
            "notice": INSUFFICIENT if row["status"] == "INSUFFICIENT_EVIDENCE" else ""}


def answer(user, request_id, *, create=False, rating=None):
    with read_connection() as db, db.cursor() as cursor:
        cursor.execute("SELECT course_id FROM retrieval_requests WHERE id=%s AND user_id=%s",
                       (request_id, user["id"]))
        owned = cursor.fetchone()
        if not owned:
            raise BusinessError(404, "NO_SEARCH", "没有这条检索记录")
    course_id = owned["course_id"]
    with transaction() as db, db.cursor() as cursor:
        search, found = visible_search(cursor, user, course_id, request_id)
        existing = message(cursor, user, search)
        if rating is not None:
            if not existing or existing["status"] != "SUCCEEDED":
                raise BusinessError(409, "NO_FEEDBACK_TARGET", "只能评价已生成的回答")
            cursor.execute("""INSERT INTO answer_feedback(message_id,rating) VALUES(%s,%s)
                              ON DUPLICATE KEY UPDATE rating=VALUES(rating)""", (existing["id"], rating))
            existing["rating"] = rating
        if existing or not create:
            return output(cursor, existing, found)

        cursor.execute("INSERT INTO qa_sessions(user_id,course_id,title) VALUES(%s,%s,%s)",
                       (user["id"], course_id, search["question"][:120]))
        session_id = cursor.lastrowid
        settings = get_settings()
        items = found["items"]
        # 只在本地模型使用演示集校准的距离门槛。云端模型的分数分布不同。
        use_model = bool(items) and (settings.model_mode == "cloud" or items[0]["distance"] <= LOCAL_MAX_DISTANCE)
        if search["embedding_profile"].startswith("ollama:") and settings.model_mode == "cloud":
            raise BusinessError(409, "MODE_CHANGED", "模型模式已切换，请重新检索")
        cursor.execute("""INSERT INTO qa_messages(session_id,request_key,question_hash,question,embedding_profile,
                          model_provider,prompt_version,attempt_count) VALUES(%s,%s,%s,%s,%s,%s,'course-v1',%s)""",
                       (session_id, search["request_key"], search["payload_hash"], search["question"],
                        search["embedding_profile"], "ollama" if settings.model_mode == "local" else "deepseek",
                        int(use_model)))
        mid = cursor.lastrowid
    try:
        text, refs, model, duration = generate(search["question"], items) if use_model else ("", [], None, 0)
        with transaction() as db, db.cursor() as cursor:
            # 验收可以说：模型可能花几秒，期间数据会变，所以发布前再次检查权限和版本。
            search, found = visible_search(cursor, user, course_id, request_id)
            cursor.execute("""UPDATE qa_messages SET answer=%s,status=%s,model_version=%s,generation_ms=%s,
                              completed_at=UTC_TIMESTAMP(6) WHERE id=%s AND status='PROCESSING'
                              AND created_at>TIMESTAMPADD(SECOND,-180,UTC_TIMESTAMP(6))""",
                           (text or None, "SUCCEEDED" if refs else "INSUFFICIENT_EVIDENCE", model, duration, mid))
            if not cursor.rowcount:
                raise BusinessError(409, "ANSWER_EXPIRED", "本次回答已超时，请重新提问")
            for item in items:
                rank = item["rank"]
                cursor.execute("""INSERT INTO answer_evidence(message_id,chunk_id,retrieval_rank,retrieval_score,
                                  sent_to_model,citation_number) VALUES(%s,%s,%s,%s,%s,%s)""",
                               (mid, item["chunk_id"], rank, 1 - item["distance"], use_model,
                                rank if rank in refs else None))
            return output(cursor, message(cursor, user, search), found)
    except Exception as exc:
        with transaction() as db, db.cursor() as cursor:
            cursor.execute("""UPDATE qa_messages SET status='FAILED',error_code=%s,completed_at=UTC_TIMESTAMP(6)
                              WHERE id=%s AND status='PROCESSING'""",
                           (exc.code if isinstance(exc, BusinessError) else "ANSWER_FAILED", mid))
        raise


def history(user):
    # 列表只给出本人的问题。点击时仍走 visible_search，不从列表返回缓存答案。
    with read_connection() as db, db.cursor() as cursor:
        cursor.execute("""SELECT r.id,c.name,m.question,m.created_at,m.status FROM qa_sessions s
          JOIN qa_messages m ON m.session_id=s.id JOIN courses c ON c.id=s.course_id
          JOIN retrieval_requests r ON r.user_id=s.user_id AND r.course_id=s.course_id AND r.request_key=m.request_key
          WHERE s.user_id=%s AND (
            EXISTS(SELECT 1 FROM enrollments e WHERE e.student_id=s.user_id AND e.course_id=c.id AND e.status='ACTIVE')
            OR EXISTS(SELECT 1 FROM course_teachers t WHERE t.teacher_id=s.user_id AND t.course_id=c.id))
          ORDER BY m.id DESC LIMIT 50""", (user["id"],))
        return cursor.fetchall()
