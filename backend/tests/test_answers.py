"""Real SeekDB transactions, deterministic model doubles. Live checks: app.check_demo."""
from uuid import uuid4
import pytest
from app.core.db import read_connection
from app.core.errors import BusinessError
from app.models.answer import validate
from app.services import answers, documents, courses
from app.workers import vectors
from test_documents import course, client, login, STUDENT, TEACHER
from test_search_api import indexed, post
from test_vector_worker import parsed, SyntheticProvider

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("bad", ['{"answer":"x","sources":[3]}','{"answer":"x","sources":[]}',
                                  '{"answer":"x","sources":[true]}','{"answer":"[9]","sources":[1]}',
                                  '{"answer":"","sources":[1]}','{"answer":"x","sources":[1,1]}'])
def test_reject_unsupported_references(bad):
    with pytest.raises(ValueError):
        validate(bad, 2)


def test_history_feedback_and_replay(client, course, indexed, monkeypatch):
    calls = []
    def generate(q, items):
        calls.append(q)
        return "依据受限资料", [1], "double", 5
    monkeypatch.setattr(answers, "generate", generate)
    login(client)
    rid = post(client, course).json()["id"]
    url = f"/api/v1/searches/{rid}"
    for _ in range(2):
        result = client.post(url+"/answer")
        assert result.json()["sources"] == [1], result.text
    assert len(calls) == 1
    assert client.get("/api/v1/history").json()[0]["id"] == rid
    for rating in ["HELPFUL","UNHELPFUL"]:
        assert client.put(url+"/feedback", json={"rating":rating}).json()["rating"] == rating
    for actor in ("teacher1","student2"):
        login(client, actor)
        assert client.get(url+"/answer").status_code == 404
        assert client.put(url+"/feedback",json={"rating":"HELPFUL"}).status_code == 404
        assert rid not in [r["id"] for r in client.get("/api/v1/history").json()]


@pytest.mark.parametrize("action", ["delete","replace","withdraw"])
@pytest.mark.parametrize("during", [True,False])
def test_all_context_revalidated(client, course, indexed, monkeypatch, action, during):
    second = parsed(course, "另一份资料".encode())
    assert vectors.run_once(document_id=second, provider=SyntheticProvider())["status"] == "ready"
    login(client)
    found = post(client, course).json()
    assert found["items"][1]["document_id"] == second
    def change():
        if action == "withdraw":
            courses.change_enrollment(STUDENT, course, False)
        elif action == "delete":
            documents.delete_document(STUDENT, second)
        else:
            documents.save_document(STUDENT, course, "替换", "x.txt", b"new", uuid4().hex,
                                    document_id=second, expected_version=1)
    def generate(q, items):
        if during:
            change()
        return "含有旧上下文", [1], "double", 1
    monkeypatch.setattr(answers, "generate", generate)
    url = f"/api/v1/searches/{found['id']}/answer"
    response = client.post(url)
    if not during:
        assert response.status_code == 200
        change()
        response = client.get(url)
    assert response.status_code == (403 if action == "withdraw" else 409)
    assert "含有旧上下文" not in response.text
    if during:
        with read_connection() as db, db.cursor() as c:
            c.execute("SELECT m.status,m.answer FROM qa_messages m JOIN qa_sessions s ON s.id=m.session_id WHERE s.course_id=%s",(course,))
            assert c.fetchone() == {"status":"FAILED","answer":None}


def test_no_material(client, course, monkeypatch):
    login(client)
    monkeypatch.setattr(answers, "generate", lambda *_:pytest.fail("empty context"))
    rid=post(client,course).json()["id"]
    assert client.post(f"/api/v1/searches/{rid}/answer").json()["status"]=="INSUFFICIENT_EVIDENCE"


def test_model_error(client, course, indexed, monkeypatch):
    def fail(*args):
        raise BusinessError(503, "ANSWER_UNAVAILABLE", "服务不可用")
    monkeypatch.setattr(answers,"generate",fail)
    login(client)
    rid=post(client,course).json()["id"]
    url=f"/api/v1/searches/{rid}/answer"
    assert client.post(url).status_code==503
    assert client.post(url).json()["status"]=="FAILED"


def test_roster_and_profile(client,course):
    login(client)
    url=f"/api/v1/courses/{course}/roster"
    assert client.get(url).status_code==403
    me="/api/v1/auth/me"
    name=client.get(me).json()["display_name"]
    assert client.put(me,json={"display_name":" ","role":"TEACHER"}).status_code==422
    assert client.put(me,json={"display_name":name,"new_password":"12345678","current_password":"bad"}).status_code==403
    assert client.put(me,json={"display_name":name,"role":"TEACHER"}).json()["role"]=="STUDENT"
    login(client,"teacher2")
    assert client.get(url).status_code==403
    login(client,"teacher1")
    assert {r["username"] for r in client.get(url).json()}=={"student1","student2"}


def test_supplement(client, course, indexed, monkeypatch):
    from app.workers.documents import run_once
    for actor in (STUDENT,TEACHER):
        doc=documents.save_document(actor,course,"补充","test.txt",b"example",uuid4().hex)["id"]
        assert run_once(document_id=doc)["status"]=="parsed"
        assert vectors.run_once(document_id=doc,provider=SyntheticProvider())["status"]=="ready"
    login(client)
    result=post(client,course).json()
    assert [x["kind"] for x in result["items"]]==["NOTE","NOTE","TEACHING"]
