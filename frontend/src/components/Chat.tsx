// The conversation: example questions, messages (answer, sources, tool log) and the question box.
import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'   // GFM tables, strikethrough, autolinks (the agent returns tables)
import { api } from '../api'
import { EXAMPLES, pick, useI18n } from '../i18n'
import type { Citation, Message, StudyArea, ToolLogEntry } from '../types'

interface Props {
  messages: Message[]
  studyArea: StudyArea | null
  busy: boolean
  onAsk: (question: string, refresh?: boolean) => void
  onShowReport: (answerId: number | null) => void
}

export default function Chat({ messages, studyArea, busy, onAsk, onShowReport }: Props) {
  const { t, lang } = useI18n()
  const [question, setQuestion] = useState('')
  const list = useRef<HTMLDivElement>(null)

  // Keep the newest message in view by scrolling the message list only (not the whole page).
  // The braces matter: an effect may only return a clean-up function.
  useEffect(() => {
    const box = list.current
    if (box) box.scrollTop = box.scrollHeight
  }, [messages.length, busy])

  function send(text: string) {
    const q = text.trim()
    if (!q || busy) return
    onAsk(q)
    setQuestion('')
  }

  return (
    <section className="chat">
      <div className="card-head"><h2>{t('chat')}</h2></div>
      <div className="messages" ref={list}>
        {messages.length === 0 && (
          <div className="examples">
            <p>{t('chatIntro')}</p>
            {EXAMPLES[lang].map((q) => (
              <button key={q} className="example" onClick={() => send(q)} disabled={busy}>{q}</button>
            ))}
          </div>
        )}
        {messages.map((m, i) => m.role === 'user'
          ? <div key={i} className="msg user" dir="auto">{m.content}</div>
          : <AssistantMessage key={i} message={m} onShowReport={onShowReport} busy={busy}
                              onRefresh={() => onAsk(messages[i - 1]?.content ?? '', true)} />)}
        {busy && <div className="msg assistant thinking"><span className="spinner" /> {t('thinking')}</div>}
      </div>
      {studyArea && <p className="study-area muted small">{t('studyArea', {
        name: pick(lang, studyArea.name, studyArea.name_en), source: sourceText(studyArea),
      })}</p>}
      <form className="ask" onSubmit={(e) => { e.preventDefault(); send(question) }}>
        <textarea value={question} rows={2} placeholder={t('placeholder')} dir="auto"
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(question) } }} />
        <button className="primary" type="submit" disabled={busy || !question.trim()}>{t('send')}</button>
      </form>
    </section>
  )

  function sourceText(area: StudyArea): string {
    if (area.source === 'click') return t('sourceClick')
    if (area.source === 'drawn') return t('sourceDrawn')
    return area.approximate ? t('sourceApproximate') : area.source
  }
}

interface AssistantProps {
  message: Message
  busy: boolean
  onShowReport: (answerId: number | null) => void
  onRefresh: () => void   // ask the same question again, without the saved result
}

function AssistantMessage({ message, busy, onShowReport, onRefresh }: AssistantProps) {
  const { t } = useI18n()
  return (
    <div className="msg assistant">
      {message.notice && <div className="notice">{message.notice}</div>}
      {message.cached && (
        <div className="notice">
          ⚡ {t('savedResult', { date: message.cached.created })}{' '}
          <button className="link-button" onClick={onRefresh} disabled={busy}>{t('recompute')}</button>
        </div>
      )}
      <div className="answer" dir="auto"><Markdown remarkPlugins={[remarkGfm]}>{message.content}</Markdown></div>
      {!!message.citations?.length && <Citations items={message.citations} />}
      {message.report_id != null && (
        <button className="link-button" onClick={() => onShowReport(message.report_id ?? null)}>📄 {t('answerReport')}</button>
      )}
      {!!message.tool_log?.length && <ToolLog entries={message.tool_log} seconds={message.seconds} />}
    </div>
  )
}

/** The cited documents; opening one shows the whole page it comes from. */
function Citations({ items }: { items: Citation[] }) {
  const { t, lang } = useI18n()
  const [pages, setPages] = useState<Record<string, string>>({})

  async function load(c: Citation) {
    const key = `${c.doc_id}-${c.page}`
    if (pages[key]) return
    try {
      const res = await api.passage(c.doc_id, c.page)
      setPages((p) => ({ ...p, [key]: res.text ?? '' }))
    } catch (e) {
      setPages((p) => ({ ...p, [key]: `⚠️ ${e instanceof Error ? e.message : e}` }))
    }
  }

  return (
    <div className="sources">
      <b>{t('sources')}</b>
      {items.map((c, i) => (
        <details key={i} onToggle={(e) => (e.currentTarget as HTMLDetailsElement).open && load(c)}>
          <summary>
            {pick(lang, c.title_ar, c.title_en)} – {t('page', { p: c.page })}
            {c.article ? ` – ${t('article', { a: c.article })}` : ''}
          </summary>
          <pre className="page-text" dir="rtl">{pages[`${c.doc_id}-${c.page}`] ?? t('loadingPage')}</pre>
          {c.source_url && <a href={c.source_url} target="_blank" rel="noreferrer">{t('openDocument')}</a>}
        </details>
      ))}
    </div>
  )
}

/** Every tool call behind the answer (ERD N5: transparency). */
function ToolLog({ entries, seconds }: { entries: ToolLogEntry[]; seconds?: number }) {
  const { t, lang } = useI18n()
  return (
    <details className="tool-log">
      <summary>{t('howTitle')}</summary>
      <p className="muted small">{t('callsSeconds', { n: entries.length, s: seconds ?? '' })}</p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>{t('logTime')}</th><th>{t('logStep')}</th><th>{t('logWhy')}</th>
              <th>{t('logInputs')}</th><th>{t('logResult')}</th><th>{t('logDuration')}</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e, i) => (
              <tr key={i}>
                <td>{e.time}</td>
                <td>
                  {pick(lang, e.step_ar, e.step_en) || e.tool}
                  <div className="muted small" dir="ltr">{e.server} · {e.tool}</div>
                </td>
                <td dir="auto">{e.reason || pick(lang, e.why_ar, e.why_en)}</td>
                <td dir="auto"><code>{e.inputs}</code></td><td dir="auto"><code>{e.result}</code></td>
                <td>{e.duration_s}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
