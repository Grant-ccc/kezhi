"""Add sample files to the seeded database course. Preserve existing uploads."""
from app.core.config import get_settings
from app.core.db import read_connection
from app.models.embedding import OllamaEmbedding
from app.services import courses, documents
from app.workers import documents as parser, vectors

TEACHER = {"id": 1, "role": "TEACHER"}
FIRST = {"id": 11, "role": "STUDENT"}
SECOND = {"id": 12, "role": "STUDENT"}
SAMPLES = [
    (TEACHER, "A · 事务原子性", "事务具有原子性，事务内的操作要么全部成功并提交，要么全部回滚，不能只完成一部分。"),
    (FIRST, "B · 我的转账例题", "转账需要扣减甲的余额、增加乙的余额。这两步应放在同一事务中，中途失败时一起回滚，避免余额不一致。我的例题金额是 80 元。"),
    (TEACHER, "C · 索引的代价", "数据库索引可以加快某些查询，但会增加存储和更新成本。维护索引会使插入和修改数据变慢。"),
    (SECOND, "D · 蓝鲸的转账练习", "为什么转账不能只扣钱，不加钱？程序中途出错怎么办？我的蓝鲸例子转账 370 元，出错要回滚。"),
    (TEACHER, "E · 第三范式与 BCNF", "对任意非平凡函数依赖 X→A（A 为单个属性），3NF 要求 X 是超键或 A 是主属性。BCNF 要求 X 必须是超键，因此 BCNF 比 3NF 更严格。"),
    (FIRST, "F · 判断范式的口诀", "判断 3NF 和 BCNF 时，我先找候选键。属于任一候选键的属性叫主属性。如果左边不是超键，右边是主属性，3NF 允许这条依赖，BCNF 不允许。"),
]


def main():
    if get_settings().model_mode != "local":
        raise SystemExit("本地演示数据只用 Ollama 处理。")
    with read_connection() as db, db.cursor() as c:
        c.execute("SELECT id FROM courses WHERE code='DB-2026-FALL' AND id=1 AND created_by=1")
        if not c.fetchone():
            raise SystemExit("未找到预置数据库原理课。")
        c.execute("SELECT id FROM enrollments WHERE course_id=1 AND student_id=12")
        enrolled = c.fetchone()
    if not enrolled:
        courses.change_enrollment(SECOND, 1, True)
    provider = OllamaEmbedding(get_settings())
    for user, title, text in SAMPLES:
        key = "kezhi-demo-v1-" + title[0]
        with read_connection() as db, db.cursor() as c:
            c.execute("SELECT id,status,content_version FROM documents WHERE owner_id=%s AND upload_request_key=%s",
                      (user["id"], key))
            row = c.fetchone()
        if row and (row["status"] in {"READY", "DELETED"} or row["content_version"] != 1):
            continue
        identifier = row["id"] if row else documents.save_document(
            user, 1, title, title[0] + ".txt", text.encode(), key)["id"]
        parser.run_once(document_id=identifier)
        result = vectors.run_once(document_id=identifier, provider=provider)
        print(title, identifier, result["status"])
        if result["status"] != "ready":
            raise SystemExit("请检查本地模型及资料状态，失败的任务需在页面重试。")


if __name__ == "__main__":
    main()
