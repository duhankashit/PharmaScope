import { useEffect, useState, type FormEvent, type KeyboardEvent } from 'react'
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  Database,
  HeartPulse,
  LoaderCircle,
  MessageSquareText,
  Pill,
  ShieldCheck,
  Sparkles,
  Table2,
  Terminal,
  TriangleAlert,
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
  insight?: string
}

type BackendStatus = 'checking' | 'online' | 'offline'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'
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

function App() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<QueryResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [backendStatus, setBackendStatus] = useState<BackendStatus>('checking')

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

    return () => controller.abort()
  }, [])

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
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: submittedQuestion }),
      })
      if (!response.ok) throw new Error(await getApiError(response))
      setResult((await response.json()) as QueryResponse)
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

  return (
    <div className="app-shell">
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
            <strong className="topbar-section">Query studio</strong>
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

        <div className="page-content">
          <section className="intro">
            <div className="eyebrow">
              <span className="eyebrow-pulse" />
              PHARMA &amp; HEALTHCARE INTELLIGENCE
            </div>
            <h1>
              Your data,
              <br />
              <span>made insightful.</span>
            </h1>
            <p>
              Ask questions in plain language. Get trustworthy answers from
              your pharma database.
            </p>
          </section>

          <section className="query-card" aria-labelledby="query-title">
            <div className="query-card-heading">
              <span className="step-number">01</span>
              <div>
                <h2 id="query-title">Ask your data</h2>
                <p>What would you like to understand?</p>
              </div>
              <span className="ai-badge">
                <Sparkles size={14} />
                AI-powered
              </span>
            </div>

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
                placeholder="e.g. Which therapeutic area has the most active drugs?"
                maxLength={2000}
                rows={3}
                disabled={loading}
              />
              <div className="query-form-footer">
                <span className="keyboard-hint">
                  <kbd>Enter</kbd> to run
                  <span className="multiline-hint">
                    <span>·</span> <kbd>Shift + Enter</kbd> for a new line
                  </span>
                </span>
                <button
                  className="submit-button"
                  type="submit"
                  disabled={loading || question.trim().length < 3}
                >
                  {loading ? (
                    <>
                      <LoaderCircle className="spin" size={17} />
                      Working
                    </>
                  ) : (
                    <>
                      Get insights
                      <ArrowRight size={17} />
                    </>
                  )}
                </button>
              </div>
            </form>

            <div className="suggestions">
              <span className="suggestion-label">TRY ASKING</span>
              {suggestions.map((suggestion) => (
                <button
                  className="suggestion-chip"
                  key={suggestion}
                  type="button"
                  onClick={() => setQuestion(suggestion)}
                  disabled={loading}
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </section>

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

          {result?.blocked && (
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

          {result && !result.blocked && (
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

          {!result && !error && !loading && (
            <section className="how-it-works" id="how-it-works">
              <div className="how-heading">
                <div>
                  <span className="result-kicker">A CLEARER WAY TO EXPLORE</span>
                  <h2>From question to insight</h2>
                </div>
                <span className="how-heading-icon">
                  <Activity size={19} />
                </span>
              </div>
              <div className="workflow-steps">
                <div className="workflow-step">
                  <span className="workflow-icon">
                    <MessageSquareText size={18} />
                  </span>
                  <div>
                    <strong>Ask naturally</strong>
                    <p>Use your own words, no SQL required.</p>
                  </div>
                  <span className="workflow-index">01</span>
                </div>
                <div className="workflow-connector" />
                <div className="workflow-step">
                  <span className="workflow-icon workflow-icon-purple">
                    <Pill size={18} />
                  </span>
                  <div>
                    <strong>Explore pharma data</strong>
                    <p>Get a safe, read-only database result.</p>
                  </div>
                  <span className="workflow-index">02</span>
                </div>
                <div className="workflow-connector" />
                <div className="workflow-step">
                  <span className="workflow-icon workflow-icon-blue">
                    <Sparkles size={18} />
                  </span>
                  <div>
                    <strong>Understand the result</strong>
                    <p>See a clear summary alongside the table.</p>
                  </div>
                  <span className="workflow-index">03</span>
                </div>
              </div>
            </section>
          )}

          <footer className="page-footer">
            <span>PharmaScope</span>
            <span>Insights grounded in your database</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

export default App
