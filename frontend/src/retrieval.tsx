import { useEffect, useRef, useState, type FormEvent } from 'react'
import { BookOpen, Download, LoaderCircle, Search, Sparkles } from 'lucide-react'
import { api, ApiError, type SearchResult } from './api'

type Answer = {
  status: 'PROCESSING' | 'SUCCEEDED' | 'FAILED' | 'INSUFFICIENT_EVIDENCE'
  answer: string | null
  sources: number[]
  notice: string
  search: SearchResult
  rating: string | null
  model_version: string | null
  generation_ms: number
}
const message = (e: unknown) => (e instanceof Error ? e.message : '操作失败，请稍后再试')
const path = (id: number) => '/searches/' + id + '/answer'

function AnswerView({
  data,
  select,
  update,
  fail,
}: {
  data: Answer
  select: (index: number) => void
  update: (a: Answer) => void
  fail: (e: unknown) => void
}) {
  const [saving, setSaving] = useState(false)
  async function rate(rating: string) {
    setSaving(true)
    try {
      update(
        await api<Answer>('/searches/' + data.search.id + '/feedback', {
          method: 'PUT',
          body: JSON.stringify({ rating }),
        }),
      )
    } catch (e) {
      fail(e)
    } finally {
      setSaving(false)
    }
  }
  if (data.status === 'PROCESSING') return <p>正在生成，请稍后查看问答记录。</p>
  if (data.status === 'FAILED') return <p className="error">生成失败，请返回课程重新提问。</p>
  if (data.status === 'INSUFFICIENT_EVIDENCE') return <p className="retrieval-notice">{data.notice}</p>
  return (
    <article className="answer-box">
      <p>{data.answer}</p>
      <div className="answer-actions">
        引用{' '}
        {data.sources.map((n) => (
          <button key={n} onClick={() => select(n - 1)}>
            [{n}] {data.search.items[n - 1].title}
          </button>
        ))}
      </div>
      <div className="answer-actions">
        {['HELPFUL', 'UNHELPFUL'].map((r, i) => (
          <button
            key={r}
            disabled={saving}
            aria-pressed={data.rating === r}
            onClick={() => void rate(r)}
          >
            {i ? '没帮助' : '有帮助'}
          </button>
        ))}
      </div>
    </article>
  )
}

function Original({ item }: { item: SearchResult['items'][number] }) {
  return (
    <>
      <p className="retrieval-source-title">
        [{item.rank}] {item.title}
      </p>
      <p className="material-hint">
        {item.kind === 'NOTE' ? '我的私人笔记' : '课程公共资料'} · 版本 {item.content_version} · 片段{' '}
        {item.chunk_index + 1}
        {item.page_number ? ' · 第 ' + item.page_number + ' 页' : ''} {item.section_title}
      </p>
      <pre className="retrieval-source-text">{item.content}</pre>
      <a className="material-action" href={'/api/v1/documents/' + item.document_id + '/download'}>
        <Download size={14} />
        下载原资料
      </a>
    </>
  )
}

export function RetrievalPanel({ courseId }: { courseId: number }) {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<SearchResult | null>(null)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(0)
  const identity = useRef<string | null>(null)
  const source = useRef<HTMLElement>(null)
  const ticket = useRef(0)
  useEffect(
    () => () => {
      ticket.current++
    },
    [],
  )
  function clear() {
    setResult(null)
    setAnswer(null)
    setSelected(0)
    setError('')
  }
  function select(index: number) {
    setSelected(index)
    if (window.innerWidth <= 1300) source.current?.scrollIntoView({ block: 'nearest' })
  }
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy || !question.trim()) return
    const seq = ++ticket.current
    clear()
    setBusy('正在检索有权访问的资料…')
    identity.current ??= crypto.randomUUID()
    try {
      const found = await api<SearchResult>('/courses/' + courseId + '/search', {
        method: 'POST',
        body: JSON.stringify({ question: question.trim(), request_key: identity.current }),
      })
      if (seq !== ticket.current) return
      if (found.status === 'FAILED') {
        identity.current = null
        throw new Error('检索失败，请检查向量服务后重试。')
      }
      if (found.status === 'PROCESSING') throw new Error('检索仍在处理中，请稍后再试。')
      if (!found.items.length) {
        setResult(found)
        identity.current = null
        return
      }
      setBusy('已找到片段，正在生成回答…')
      const data = await api<Answer>(path(found.id), { method: 'POST' })
      if (seq !== ticket.current) return
      identity.current = null
      setResult(data.search)
      setAnswer(data)
      setSelected((data.sources[0] ?? 1) - 1)
    } catch (e) {
      if (seq === ticket.current) {
        setError(message(e))
        if (e instanceof ApiError) identity.current = null
      }
    } finally {
      if (seq === ticket.current) setBusy('')
    }
  }
  const current = result?.items[selected]
  return (
    <>
      <section className="question-pane retrieval-pane">
        <div className="question-header">
          <Sparkles size={18} />
          课程问答
        </div>
        <div className="retrieval-body" aria-live="polite">
          {busy && (
            <p className="retrieval-progress">
              <LoaderCircle size={17} className="spin" />
              {busy}
            </p>
          )}
          {error && (
            <p role="alert" className="error-banner">
              {error}
            </p>
          )}
          {!result && !busy && !error && (
            <div className="question-empty">
              <span className="question-symbol">
                <Search size={29} />
              </span>
              <h2>想了解哪部分内容？</h2>
            </div>
          )}
          {answer && (
            <AnswerView
              data={answer}
              select={select}
              update={(a) => setAnswer((old) => (old?.search.id === a.search.id ? a : old))}
              fail={(e) => {
                clear()
                setError(message(e))
              }}
            />
          )}
          {result && !result.items.length && <p className="retrieval-notice">{result.notice}</p>}
          {!!result?.items.length && (
            <div className="retrieval-results">
              <small>相关片段</small>
              {result.items.map((x, i) => (
                <button
                  key={x.chunk_id}
                  aria-pressed={selected === i}
                  className={'retrieval-hit ' + (selected === i ? 'selected' : '')}
                  onClick={() => select(i)}
                >
                  <span className="retrieval-rank">[{x.rank}]</span>
                  <div>
                    <strong>{x.title}</strong>
                    <small>
                      {x.kind === 'NOTE' ? '私人笔记' : '公共资料'} · 距离 {x.distance.toFixed(3)}{' '}
                      {answer?.sources.includes(x.rank) ? ' · 已引用' : ''}
                    </small>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
        <form className="question-input retrieval-form" onSubmit={submit}>
          <textarea
            id="ask"
            aria-label="你的课程问题"
            placeholder="输入课程问题…"
            maxLength={600}
            disabled={!!busy}
            value={question}
            onChange={(e) => {
              setQuestion(e.target.value)
              identity.current = null
              clear()
            }}
          />
          <div className="retrieval-controls">
            <small>{question.length}/600</small>
            <button className="button primary" disabled={!!busy || !question.trim()}>
              <Sparkles size={15} />
              {result ? '重新提问' : '提问'}
            </button>
          </div>
        </form>
      </section>
      <section ref={source} className="citations-pane retrieval-source">
        <h2>
          <BookOpen size={18} />
          片段原文
        </h2>
        {current ? (
          <Original item={current} />
        ) : (
          <div className="small-empty">
            <BookOpen size={30} />
            <p>选择引用查看原文</p>
          </div>
        )}
      </section>
    </>
  )
}

export function HistoryPage() {
  const [rows, setRows] = useState<
    { id: number; name: string; question: string; created_at: string; status: string }[]
  >([])
  const [data, setData] = useState<Answer | null>(null)
  const [selected, select] = useState(0)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  useEffect(() => {
    api<typeof rows>('/history')
      .then(setRows)
      .catch((e) => setError(message(e)))
      .finally(() => setBusy(false))
  }, [])
  async function open(id: number) {
    setData(null)
    setError('')
    setBusy(true)
    try {
      const a = await api<Answer>(path(id))
      setData(a)
      select((a.sources[0] ?? 1) - 1)
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="content subpage">
      <h1>问答记录</h1>
      <div className="history-layout">
        <div className="retrieval-results">
          {!busy && !rows.length && !error && <p>还没有问答记录。</p>}
          {rows.map((x) => (
            <button
              disabled={busy}
              className={'retrieval-hit ' + (data?.search.id === x.id ? 'selected' : '')}
              key={x.id}
              onClick={() => void open(x.id)}
            >
              <div>
                <small>
                  {x.name} · {new Date(x.created_at + 'Z').toLocaleString()}{' '}
                  {x.status === 'FAILED'
                    ? ' · 生成失败'
                    : x.status === 'INSUFFICIENT_EVIDENCE'
                      ? ' · 资料不足'
                      : ''}
                </small>
                <strong>{x.question}</strong>
              </div>
            </button>
          ))}
        </div>
        <section className="retrieval-source">
          {error && <p className="error-banner">{error}</p>}
          {data && (
            <>
              <h2>{data.search.question}</h2>
              <AnswerView
                key={data.search.id}
                data={data}
                select={select}
                update={(a) => setData((old) => (old?.search.id === a.search.id ? a : old))}
                fail={(e) => {
                  setData(null)
                  setError(message(e))
                }}
              />
              {data.sources.length > 0 && <Original item={data.search.items[selected]} />}
            </>
          )}
        </section>
      </div>
    </main>
  )
}
