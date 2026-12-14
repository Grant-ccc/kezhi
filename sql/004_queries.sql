-- 普通查询，课程基本信息
SELECT id,code,name,capacity,enrollment_status FROM courses WHERE name LIKE '%数据库%' ORDER BY id;

-- 追踪研讨课的选退课状态，退课后记录仍在
SELECT c.code,u.username,e.status,e.enrolled_at,e.dropped_at
FROM enrollments e JOIN users u ON u.id=e.student_id JOIN courses c ON c.id=e.course_id
WHERE c.code='DB-LAB-2026' ORDER BY u.username;

-- JOIN: courses taught by a teacher (example teacher id = 1).
SELECT c.id,c.name,u.display_name
FROM courses c JOIN course_teachers ct ON ct.course_id=c.id
JOIN users u ON u.id=ct.teacher_id
WHERE ct.teacher_id=1 ORDER BY c.id;

-- Aggregate separately before joining to prevent multiplied counts.
SELECT c.id,c.name,COALESCE(e.enrolled_count,0) AS enrolled_count,
       COALESCE(d.document_count,0) AS document_count
FROM courses c
LEFT JOIN (SELECT course_id,COUNT(*) AS enrolled_count FROM enrollments WHERE status='ACTIVE' GROUP BY course_id) e ON e.course_id=c.id
LEFT JOIN (SELECT course_id,COUNT(*) AS document_count FROM documents WHERE kind='TEACHING' AND status<>'DELETED' GROUP BY course_id) d ON d.course_id=c.id
ORDER BY c.id;

-- 仅核对预置 student1 的最近一次成功问答的来源，不输出笔记正文
SELECT m.id AS answer_id,a.retrieval_rank,a.citation_number,d.kind,d.id AS doc_id,ch.content_version
FROM qa_messages m JOIN answer_evidence a ON m.id=a.message_id
JOIN document_chunks ch ON ch.id=a.chunk_id JOIN documents d ON d.id=ch.document_id
WHERE m.id=(SELECT MAX(m2.id) FROM qa_messages m2 JOIN qa_sessions s ON s.id=m2.session_id
            WHERE s.user_id=11 AND s.course_id=1 AND m2.status='SUCCEEDED')
ORDER BY a.retrieval_rank;

-- Index inspection on real seeded data.
EXPLAIN SELECT course_id FROM enrollments WHERE student_id=11 AND status='ACTIVE';
