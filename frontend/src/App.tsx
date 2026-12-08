import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react'
import {
  ArrowRight,
  ArrowUp,
  CheckCircle2,
  ChevronDown,
  Database,
  Clock3,
  HeartPulse,
  KeyRound,
  LoaderCircle,
  LogOut,
  Mail,
  MessageSquareText,
  Plus,
  ShieldCheck,
  Sparkles,
  Table2,
  Terminal,
  TriangleAlert,
  UserRound,
} from 'lucide-react'
import './App.css'

type QueryResponse = {
  question: string
  blocked: boolean
  message?: string
  columns?: string[]
  rows?: Record<string, unknown>[]
  row_count?: number
  sql?: string
  chart_data?: ChartData
  insight?: string
  evaluation?: EvaluationScores | null
  evaluation_error?: string
  conversation_id: string
  history_entry: ConversationEntry
}

type EvaluationScores = {
  sql_satisfaction: number
  answer_satisfaction: number
}

type ChartData = {
  category_column: string
  value_column: string
  labels: string[]
  values: number[]
  total_categories: number
  truncated: boolean
}

type ChartType = 'bar' | 'pie'

type BackendStatus = 'checking' | 'online' | 'offline'

type User = {
  userid: string
  name: string
  email: string
}

type ConversationEntry = {
  user_message: string
  ai_message: string
  sql: string | null
  table_response: {
    columns?: string[]
    rows?: Record<string, unknown>[]
    row_count?: number
    chart_data?: ChartData
    blocked?: boolean
    message?: string
  }
  date: string
  time: string
  evaluation?: EvaluationScores
  evaluation_error?: string
}

type ConversationSummary = {
  conversationid: string
  title: string
  created_at: string | null
  updated_at: string | null
  turn_count: number
}

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? '/api'
).replace(/\/+$/, '')

const suggestions = [
  'Which drugs are currently active?',
  'How many prescriptions are on hold?',
  'Show drug counts by therapeutic area',
]

async function getApiError(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (
      typeof body === 'object' &&
      body !== null &&
      'detail' in body &&
      typeof body.detail === 'string'
    ) {
      return body.detail
    }
  } catch {
    return `The API returned an error (${response.status}).`
  }
  return `The API returned an error (${response.status}).`
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function formatColumn(column: string): string {
  return column
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function DataTable({
  columns,
  rows,
}: {
  columns: string[]
  rows: Record<string, unknown>[]
}) {
  if (columns.length === 0) {
    return (
      <div className="history-empty-table">
        <Database size={16} />
        No table results for this turn.
      </div>
    )
  }

  return (
    <div className="table-scroll history-table-scroll">
      <table>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column}>{formatColumn(column)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length ? (
            rows.map((row, rowIndex) => (
              <tr key={rowIndex}>
                {columns.map((column) => (
                  <td key={column}>{formatCell(row[column])}</td>
                ))}
              </tr>
            ))
          ) : (
            <tr>
              <td className="empty-table-cell" colSpan={columns.length}>
                No matching records were found.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

function EvaluationScoresPanel({
  scores,
}: {
  scores: EvaluationScores
}) {
  return (
    <div className="evaluation-scores" aria-label="Answer evaluation scores">
      <div className="evaluation-score">
        <div>
          <span>SQL satisfaction</span>
          <strong>{scores.sql_satisfaction}%</strong>
        </div>
        <progress
          max={100}
          value={scores.sql_satisfaction}
          aria-label={`SQL satisfaction ${scores.sql_satisfaction} out of 100`}
        />
      </div>
      <div className="evaluation-score">
        <div>
          <span>Answer satisfaction</span>
          <strong>{scores.answer_satisfaction}%</strong>
        </div>
        <progress
          max={100}
          value={scores.answer_satisfaction}
          aria-label={`Answer satisfaction ${scores.answer_satisfaction} out of 100`}
        />
      </div>
    </div>
  )
}

const chartColors = [
  '#13866a',
  '#4a90a4',
  '#7b78b8',
  '#d38a4a',
  '#c35b69',
  '#67945b',
  '#6479bd',
  '#a06b9c',
  '#b69b4a',
  '#4a9b91',
  '#8a6b55',
  '#707070',
]

function ResultChart({ data }: { data: ChartData }) {
  const [enabled, setEnabled] = useState(false)
  const [chartType, setChartType] = useState<ChartType>('bar')
  const maximum = Math.max(...data.values)
  const total = data.values.reduce((sum, value) => sum + value, 0)
  const pieStops = data.values.map((value, index) => {
    const startAngle = data.values
      .slice(0, index)
      .reduce((angle, previousValue) => angle + (previousValue / total) * 360, 0)
    const endAngle = startAngle + (value / total) * 360
    return `${chartColors[index % chartColors.length]} ${startAngle}deg ${endAngle}deg`
  })

  return (
    <section className="response-chart">
      <div className="response-chart-heading">
        <div>
          <strong>Chart</strong>
          <span>
            {formatColumn(data.value_column)} by{' '}
            {formatColumn(data.category_column)}
          </span>
        </div>
        <label className="chart-toggle">
          <input
            type="checkbox"
            checked={enabled}
            onChange={(event) => setEnabled(event.target.checked)}
          />
          <span>Show chart</span>
        </label>
      </div>

      {enabled && (
        <div className="response-chart-content">
          <div className="chart-type-selector" role="group" aria-label="Chart type">
            <button
              type="button"
              aria-pressed={chartType === 'bar'}
              onClick={() => setChartType('bar')}
            >
              Bar
            </button>
            <button
              type="button"
              aria-pressed={chartType === 'pie'}
              onClick={() => setChartType('pie')}
            >
              Pie
            </button>
          </div>
          {data.truncated && (
            <p className="chart-truncated">
              Showing the top {data.labels.length} of {data.total_categories}{' '}
              categories.
            </p>
          )}
          {chartType === 'bar' ? (
            <div
              className="bar-chart"
              role="img"
              aria-label={`${formatColumn(data.value_column)} by ${formatColumn(data.category_column)}`}
            >
              {data.labels.map((label, index) => (
                <div className="bar-chart-row" key={`${label}-${index}`}>
                  <span className="bar-chart-label" title={label}>
                    {label}
                  </span>
                  <span className="bar-chart-track">
                    <span
                      className="bar-chart-fill"
                      style={{
                        width: `${maximum > 0 ? (data.values[index] / maximum) * 100 : 0}%`,
                      }}
                    />
                  </span>
                  <strong>{formatCell(data.values[index])}</strong>
                </div>
              ))}
            </div>
          ) : (
            <div className="pie-chart-layout">
              <div
                className="pie-chart"
                role="img"
                aria-label={`${formatColumn(data.value_column)} by ${formatColumn(data.category_column)}`}
                style={{
                  backgroundImage: `conic-gradient(${pieStops.join(', ')})`,
                }}
              />
              <ul className="pie-chart-legend">
                {data.labels.map((label, index) => (
                  <li key={`${label}-${index}`}>
                    <span
                      className="pie-chart-swatch"
                      style={{
                        backgroundColor:
                          chartColors[index % chartColors.length],
                      }}
                    />
                    <span className="pie-chart-label" title={label}>
                      {label}
                    </span>
                    <strong>{formatCell(data.values[index])}</strong>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  )
}

function LoginPage({
  onLogin,
}: {
  onLogin: (user: User) => void
}) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (loading) return
    setLoading(true)
    setError(null)
    try {
      const response = await fetch(`${API_BASE_URL}/auth/login`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      if (!response.ok) throw new Error(await getApiError(response))
      const body = (await response.json()) as { user: User }
      onLogin(body.user)
    } catch (reason: unknown) {
      setError(
        reason instanceof Error ? reason.message : 'Unable to sign in.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-brand">
          <span className="login-brand-mark">
            <HeartPulse size={23} />
          </span>
          <span>PharmaScope</span>
        </div>
        <div className="login-heading">
          <span className="login-kicker">HEALTHCARE INTELLIGENCE</span>
          <h1>Welcome back</h1>
          <p>Sign in to explore your pharma data and saved conversations.</p>
        </div>
        <form className="login-form" onSubmit={handleLogin}>
          <label htmlFor="login-email">Email address</label>
          <span className="login-input-wrap">
            <Mail size={17} />
            <input
              id="login-email"
              type="email"
              autoComplete="username"
              placeholder="you@company.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              disabled={loading}
            />
          </span>
          <label htmlFor="login-password">Password</label>
          <span className="login-input-wrap">
            <KeyRound size={17} />
            <input
              id="login-password"
              type="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              disabled={loading}
            />
          </span>
          {error && (
            <p className="login-error" role="alert">
              <TriangleAlert size={15} />
              {error}
            </p>
          )}
          <button className="login-submit" type="submit" disabled={loading}>
            {loading ? (
              <>
                <LoaderCircle className="spin" size={17} />
                Signing in
              </>
            ) : (
              <>
                Sign in
                <ArrowRight size={17} />
              </>
            )}
          </button>
        </form>
        <div className="login-security">
          <ShieldCheck size={16} />
          Secure, read-only access to healthcare insights
        </div>
      </section>
    </main>
  )
}

function App() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<QueryResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [backendStatus, setBackendStatus] = useState<BackendStatus>('checking')
  const [user, setUser] = useState<User | null>(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [authError, setAuthError] = useState<string | null>(null)
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null)
  const [conversationEntries, setConversationEntries] = useState<ConversationEntry[]>([])
  const [historyLoading, setHistoryLoading] = useState(false)
  const chatScrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const controller = new AbortController()

    fetch(`${API_BASE_URL}/health`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Backend health check failed')
        setBackendStatus('online')
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === 'AbortError') return
        setBackendStatus('offline')
      })

    fetch(`${API_BASE_URL}/auth/me`, {
      credentials: 'include',
      signal: controller.signal,
    })
      .then(async (response) => {
        if (response.status === 401) return null
        if (!response.ok) throw new Error(await getApiError(response))
        return (await response.json()) as { user: User }
      })
      .then((body) => {
        if (body) {
          setHistoryLoading(true)
          setUser(body.user)
        }
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === 'AbortError') return
        setAuthError(
          reason instanceof Error ? reason.message : 'Could not verify session.',
        )
      })
      .finally(() => setAuthLoading(false))

    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!user) return
    const controller = new AbortController()
    fetch(`${API_BASE_URL}/conversations`, {
      credentials: 'include',
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error(await getApiError(response))
        return (await response.json()) as {
          conversations: ConversationSummary[]
        }
      })
      .then((body) => setConversations(body.conversations))
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === 'AbortError') return
        setError(
          reason instanceof Error
            ? `Could not load conversation history: ${reason.message}`
            : 'Could not load conversation history.',
        )
      })
      .finally(() => setHistoryLoading(false))
    return () => controller.abort()
  }, [user])

  useEffect(() => {
    const chatScroll = chatScrollRef.current
    if (chatScroll) {
      chatScroll.scrollTo({
        top: chatScroll.scrollHeight,
        behavior: 'smooth',
      })
    }
  }, [conversationEntries, loading, error])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const submittedQuestion = question.trim()
    if (submittedQuestion.length < 3 || loading) return

    setLoading(true)
    setResult(null)
    setError(null)

    try {
      const response = await fetch(`${API_BASE_URL}/query`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: submittedQuestion,
          conversation_id: activeConversationId,
        }),
      })
      if (!response.ok) throw new Error(await getApiError(response))
      const body = (await response.json()) as QueryResponse
      setResult(body)
      setQuestion('')
      setActiveConversationId(body.conversation_id)
      setConversationEntries((entries) => [...entries, body.history_entry])
      setConversations((items) => {
        const existing = items.find(
          (item) => item.conversationid === body.conversation_id,
        )
        if (existing) {
          return [
            {
              ...existing,
              updated_at: `${body.history_entry.date}T${body.history_entry.time}`,
              turn_count: existing.turn_count + 1,
            },
            ...items.filter(
              (item) => item.conversationid !== body.conversation_id,
            ),
          ]
        }
        return [
          {
            conversationid: body.conversation_id,
            title: submittedQuestion.slice(0, 80),
            created_at: `${body.history_entry.date}T${body.history_entry.time.replace(' UTC', '')}Z`,
            updated_at: `${body.history_entry.date}T${body.history_entry.time.replace(' UTC', '')}Z`,
            turn_count: 1,
          },
          ...items,
        ]
      })
    } catch (reason: unknown) {
      setError(
        reason instanceof Error
          ? reason.message
          : 'Unable to reach the query service. Check that the backend is running.',
      )
    } finally {
      setLoading(false)
    }
  }

  function handleLoginSuccess(authenticatedUser: User) {
    setAuthError(null)
    setHistoryLoading(true)
    setUser(authenticatedUser)
  }

  function startNewChat() {
    setActiveConversationId(null)
    setConversationEntries([])
    setQuestion('')
    setResult(null)
    setError(null)
  }

  async function openConversation(conversationId: string) {
    setHistoryLoading(true)
    setError(null)
    try {
      const response = await fetch(
        `${API_BASE_URL}/conversations/${encodeURIComponent(conversationId)}`,
        { credentials: 'include' },
      )
      if (!response.ok) throw new Error(await getApiError(response))
      const body = (await response.json()) as {
        conversation: {
          conversationid: string
          messages: ConversationEntry[]
        }
      }
      setActiveConversationId(body.conversation.conversationid)
      setConversationEntries(body.conversation.messages ?? [])
      setQuestion('')
      setResult(null)
    } catch (reason: unknown) {
      setError(
        reason instanceof Error
          ? reason.message
          : 'Could not open this conversation.',
      )
    } finally {
      setHistoryLoading(false)
    }
  }

  async function handleLogout() {
    try {
      await fetch(`${API_BASE_URL}/auth/logout`, {
        method: 'POST',
        credentials: 'include',
      })
    } catch {
      setAuthError('Could not contact the server to sign out.')
    } finally {
      setUser(null)
      setConversations([])
      startNewChat()
    }
  }

  function handleQuestionKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  const statusLabel = {
    checking: 'Connecting',
    online: 'API connected',
    offline: 'API unavailable',
  }[backendStatus]

  if (authLoading) {
    return (
      <main className="auth-loading">
        <LoaderCircle className="spin" size={22} />
        <span>Checking your session…</span>
      </main>
    )
  }

  if (!user) {
    return (
      <>
        <LoginPage onLogin={handleLoginSuccess} />
        {authError && <p className="auth-status-error">{authError}</p>}
      </>
    )
  }

  return (
    <div className="app-shell">
      <aside className="history-sidebar">
        <a className="sidebar-brand" href="#workspace" aria-label="PharmaScope home">
          <span className="sidebar-brand-mark">
            <HeartPulse size={21} />
          </span>
          <span>
            <strong>PharmaScope</strong>
            <small>Healthcare intelligence</small>
          </span>
        </a>
        <button
          className="new-chat-button"
          type="button"
          onClick={startNewChat}
          disabled={loading || historyLoading}
          aria-label="Start a new chat"
        >
          <Plus size={17} />
          <span>New chat</span>
          <span className="new-chat-shortcut">+</span>
        </button>
        <div className="history-heading">
          <span>CONVERSATION HISTORY</span>
          <MessageSquareText size={14} />
        </div>
        <div className="history-list">
          {historyLoading && conversations.length === 0 ? (
            <div className="history-loading">
              <LoaderCircle className="spin" size={15} />
              Loading history
            </div>
          ) : conversations.length === 0 ? (
            <div className="history-empty">
              <MessageSquareText size={18} />
              <span>Your conversations will appear here.</span>
            </div>
          ) : (
            conversations.map((conversation) => (
              <button
                className={`history-item ${
                  activeConversationId === conversation.conversationid
                    ? 'history-item-active'
                    : ''
                }`}
                key={conversation.conversationid}
                type="button"
                onClick={() => openConversation(conversation.conversationid)}
                disabled={historyLoading || loading}
              >
                <MessageSquareText size={15} />
                <span className="history-item-copy">
                  <strong>{conversation.title}</strong>
                  <small>
                    <Clock3 size={11} />
                    {conversation.turn_count}{' '}
                    {conversation.turn_count === 1 ? 'query' : 'queries'}
                  </small>
                </span>
              </button>
            ))
          )}
        </div>
        <div className="sidebar-account">
          <span className="account-avatar">
            <UserRound size={16} />
          </span>
          <span className="account-copy">
            <strong>{user.name}</strong>
            <small>{user.email}</small>
          </span>
          <button
            className="logout-button"
            type="button"
            onClick={handleLogout}
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={16} />
          </button>
        </div>
      </aside>
      <main className="main-content" id="workspace">
        <header className="topbar">
          <div className="topbar-branding">
            <a className="topbar-brand" href="#workspace" aria-label="PharmaScope home">
              <span className="topbar-brand-mark">
                <HeartPulse size={18} strokeWidth={2.2} />
              </span>
              <span>PharmaScope</span>
            </a>
            <span className="topbar-divider" />
            <strong className="topbar-section">
              {activeConversationId
                ? conversations.find(
                    (conversation) =>
                      conversation.conversationid === activeConversationId,
                  )?.title ?? 'Conversation'
                : 'New chat'}
            </strong>
          </div>
          <div
            className={`connection-status connection-${backendStatus}`}
            role="status"
          >
            {backendStatus === 'online' ? (
              <CheckCircle2 size={15} />
            ) : backendStatus === 'offline' ? (
              <TriangleAlert size={15} />
            ) : (
              <LoaderCircle className="spin" size={15} />
            )}
            <span>{statusLabel}</span>
          </div>
        </header>

        <div
          className={`chat-workspace ${
            conversationEntries.length > 0 ? 'chat-workspace-active' : ''
          }`}
        >
          <div className="chat-scroll" ref={chatScrollRef}>
            {conversationEntries.length === 0 && (
              <section className="welcome-screen">
                <span className="welcome-mark">
                  <HeartPulse size={25} />
                </span>
                <h1>What can I help you explore?</h1>
                <p>
                  Ask a question about your pharma and healthcare data.
                </p>
                <div className="prompt-grid">
                  {suggestions.map((suggestion) => (
                    <button
                      className="prompt-card"
                      key={suggestion}
                      type="button"
                      onClick={() => setQuestion(suggestion)}
                      disabled={loading}
                    >
                      <span>{suggestion}</span>
                      <ArrowRight size={16} />
                    </button>
                  ))}
                </div>
              </section>
            )}

            {conversationEntries.length > 0 && (
              <section className="conversation-thread" aria-label="Conversation">
              {conversationEntries.map((entry, index) => (
                <article
                  className="thread-turn"
                  key={`${activeConversationId ?? 'new'}-${entry.date}-${entry.time}-${index}`}
                >
                  <div className="thread-user">
                    <span className="thread-user-avatar">
                      <UserRound size={14} />
                    </span>
                    <div className="thread-user-content">
                      <strong>{user.name}</strong>
                      <p>{entry.user_message}</p>
                    </div>
                    <time>
                      {entry.date} · {entry.time}
                    </time>
                  </div>
                  <div className="thread-assistant">
                    <span className="thread-ai-avatar">
                      <Sparkles size={15} />
                    </span>
                    <div className="thread-assistant-content">
                      <strong>PharmaScope</strong>
                      <p>{entry.ai_message}</p>
                      {entry.evaluation ? (
                        <EvaluationScoresPanel scores={entry.evaluation} />
                      ) : !entry.table_response.blocked ? (
                        <p className="evaluation-unavailable" role="status">
                          {entry.evaluation_error ??
                            'Evaluation is unavailable for this saved answer.'}
                        </p>
                      ) : null}
                      {entry.table_response.chart_data && (
                        <ResultChart data={entry.table_response.chart_data} />
                      )}
                      {!entry.table_response.blocked && (
                        <details className="thread-details">
                          <summary>
                            <Table2 size={14} />
                            Results ({entry.table_response.row_count ?? 0} rows)
                            <ChevronDown size={14} />
                          </summary>
                          <DataTable
                            columns={entry.table_response.columns ?? []}
                            rows={entry.table_response.rows ?? []}
                          />
                        </details>
                      )}
                      {entry.sql && (
                        <details className="thread-details thread-sql">
                          <summary>
                            <Terminal size={14} />
                            SQL query
                            <ChevronDown size={14} />
                          </summary>
                          <pre>{entry.sql}</pre>
                        </details>
                      )}
                    </div>
                  </div>
                </article>
              ))}
              </section>
            )}

          {error && (
            <section className="feedback-card error-card" role="alert">
              <span className="feedback-icon error-icon">
                <TriangleAlert size={20} />
              </span>
              <div>
                <h2>We couldn’t complete that query</h2>
                <p>{error}</p>
              </div>
            </section>
          )}

          {loading && (
            <section className="loading-card" role="status" aria-live="polite">
              <span className="loading-icon">
                <LoaderCircle className="spin" size={22} />
              </span>
              <div>
                <strong>Finding your insight</strong>
                <p>Checking your question, querying data, and preparing a summary.</p>
              </div>
              <div className="loading-track">
                <span />
              </div>
            </section>
          )}

          {result?.blocked && conversationEntries.length === 0 && (
            <section className="feedback-card blocked-card" role="status">
              <span className="feedback-icon blocked-icon">
                <ShieldCheck size={21} />
              </span>
              <div>
                <span className="result-kicker">QUERY OUTSIDE SCOPE</span>
                <h2>Let’s keep it focused</h2>
                <p>{result.message}</p>
              </div>
            </section>
          )}

          {result && !result.blocked && conversationEntries.length === 0 && (
            <section className="result-card" aria-labelledby="result-title">
              <div className="result-heading">
                <div>
                  <span className="result-kicker">YOUR QUERY RESULTS</span>
                  <h2 id="result-title">Here’s what we found</h2>
                </div>
                <span className="result-success">
                  <CheckCircle2 size={15} />
                  Complete
                </span>
              </div>

              {result.insight && (
                <div className="insight-panel">
                  <span className="insight-icon">
                    <Sparkles size={19} />
                  </span>
                  <div>
                    <span className="insight-label">KEY INSIGHT</span>
                    <p>{result.insight}</p>
                  </div>
                </div>
              )}

              <div className="results-toolbar">
                <div className="table-title">
                  <span className="table-icon">
                    <Table2 size={17} />
                  </span>
                  <strong>Data preview</strong>
                  <span className="row-count">
                    {result.row_count ?? result.rows?.length ?? 0} rows
                  </span>
                </div>
                {result.sql && (
                  <details className="sql-details">
                    <summary>
                      <Terminal size={15} />
                      View SQL
                      <ChevronDown className="sql-chevron" size={14} />
                    </summary>
                    <pre>{result.sql}</pre>
                  </details>
                )}
              </div>

              <div className="table-scroll">
                {result.columns?.length ? (
                  <table>
                    <thead>
                      <tr>
                        {result.columns.map((column) => (
                          <th key={column}>{formatColumn(column)}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {result.rows?.length ? (
                        result.rows.map((row, rowIndex) => (
                          <tr key={rowIndex}>
                            {result.columns?.map((column) => (
                              <td key={column}>{formatCell(row[column])}</td>
                            ))}
                          </tr>
                        ))
                      ) : (
                        <tr>
                          <td
                            className="empty-table-cell"
                            colSpan={result.columns?.length}
                          >
                            No matching records were found.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                ) : (
                  <div className="empty-table">
                    <Database size={20} />
                    <span>No tabular results were returned.</span>
                  </div>
                )}
              </div>
              <div className="result-footnote">
                <ShieldCheck size={14} />
                Results are read-only and limited for safe preview.
              </div>
            </section>
          )}

          </div>

          <div className="composer-dock">
            <section className="query-card" aria-label="Ask PharmaScope">
              <form onSubmit={handleSubmit}>
                <label className="visually-hidden" htmlFor="question">
                  Ask a pharma or healthcare database question
                </label>
                <textarea
                  id="question"
                  name="question"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  onKeyDown={handleQuestionKeyDown}
                  placeholder="Message PharmaScope"
                  maxLength={2000}
                  rows={2}
                  disabled={loading}
                />
                <div className="query-form-footer">
                  <span className="keyboard-hint">
                    <kbd>Enter</kbd> to send
                    <span className="multiline-hint">
                      <span>·</span> <kbd>Shift + Enter</kbd> for a new line
                    </span>
                  </span>
                  <button
                    className="submit-button"
                    type="submit"
                    aria-label="Send message"
                    disabled={loading || question.trim().length < 3}
                  >
                    {loading ? (
                      <LoaderCircle className="spin" size={18} />
                    ) : (
                      <ArrowUp size={19} />
                    )}
                  </button>
                </div>
              </form>
            </section>
            <p className="chat-disclaimer">
              PharmaScope can make mistakes. Verify important results against your database.
            </p>
          </div>
        </div>
      </main>
    </div>
  )
}

export default App
