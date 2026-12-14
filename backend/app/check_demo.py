"""Run after app.demo, before editing the six seed documents. Local inference only."""
from uuid import uuid4
from app.demo import FIRST, SECOND, TEACHER
from app.core.config import get_settings
from app.core.db import read_connection
from app.retrieval.search import candidates
from app.models.embedding import OllamaEmbedding
from app.services import answers, retrieval

if __name__ == "__main__":
    if get_settings().model_mode != "local":
        raise SystemExit("This check runs only in local mode.")
    with read_connection() as db, db.cursor() as c:
        c.execute("SELECT id,title FROM documents WHERE course_id=1 AND upload_request_key LIKE 'kezhi-demo-v1-%'")
        titles = {row["id"]: row["title"][0] for row in c.fetchall()}
        for user, expected in [(FIRST, "ABCEF"), (SECOND, "ACDE"), (TEACHER, "ACE")]:
            rows = candidates(c, actor_id=user["id"], course_id=1, profile=OllamaEmbedding.profile)
            actual = {titles[row["document_id"]] for row in rows if row["document_id"] in titles}
            print("候选", user["id"], sorted(actual))
            assert actual == set(expected)
    for user, question, expected in [
        (FIRST, "为什么转账不能只扣钱，不加钱？程序中途出错怎么办？", "AB"),
        (FIRST, "明天上海会下雨吗？", ""),
        (FIRST, "结合老师的课件和我的笔记，解释 BCNF 与 3NF 的区别。", "EF"),
        (SECOND, "为什么转账失败要回滚？我的例子是多少元？", "D"),
    ]:
        result = retrieval.submit(user, 1, question, uuid4().hex)
        print(question, [(item["title"], round(item["distance"], 3)) for item in result["items"]], flush=True)
        answer = answers.answer(user, result["id"], create=True)
        print(answer["status"], answer["answer"], answer["sources"], answer["generation_ms"], flush=True)
        refs = {result["items"][n-1]["title"][0] for n in answer["sources"]}
        assert set(expected) <= refs
        if not expected:
            assert answer["status"] == "INSUFFICIENT_EVIDENCE" and not refs
        if user == FIRST:
            assert "蓝鲸" not in str(answer) and "370 元" not in str(answer["answer"])
