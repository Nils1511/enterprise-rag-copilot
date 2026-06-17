import React, { useState, useEffect } from 'react'
import { 
  Compass, Shield, FileText, Send, Layers, 
  CheckCircle, Database, PlayCircle, Loader2, 
  Lock, AlertTriangle, UserCheck, BarChart3, HelpCircle, 
  ExternalLink, Trash2, Clock, DollarSign, RefreshCw, AlertCircle
} from 'lucide-react'
import { 
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, 
  PieChart, Pie, Cell, AreaChart, Area 
} from 'recharts'

export default function App() {
  const [loggedIn, setLoggedIn] = useState(false)
  const [loadingSSO, setLoadingSSO] = useState(false)
  const [activeTab, setActiveTab] = useState('dashboard')
  
  // API State
  const [stats, setStats] = useState(null)
  const [documents, setDocuments] = useState([])
  const [auditLogs, setAuditLogs] = useState([])
  const [answerBank, setAnswerBank] = useState([])
  
  // Interactive Copilot State
  const [query, setQuery] = useState('')
  const [copilotLoading, setCopilotLoading] = useState(false)
  const [copilotResult, setCopilotResult] = useState(null)
  const [reviewComment, setReviewComment] = useState('')
  const [reviewAnswer, setReviewAnswer] = useState('')
  const [submittingReview, setSubmittingReview] = useState(false)
  const [showRawJson, setShowRawJson] = useState(false)

  // Ingestion State
  const [ingestPath, setIngestPath] = useState('d:\\CompanyAssignments\\Businos\\Businos_AI_Engineer_Candidate_Dataset')
  const [ingesting, setIngesting] = useState(false)
  const [ingestResult, setIngestResult] = useState(null)

  // Batch Processing State
  const [batchFile, setBatchFile] = useState(null)
  const [batchLoading, setBatchLoading] = useState(false)
  const [batchResults, setBatchResults] = useState([])

  // Evaluation Harness State
  const [evaluating, setEvaluating] = useState(false)
  const [evalResult, setEvalResult] = useState(null)
  const [evalPath, setEvalPath] = useState('d:\\CompanyAssignments\\Businos\\Businos_AI_Engineer_Candidate_Dataset\\14_visible_question_set.csv')
  const [evalOutPath, setEvalOutPath] = useState('d:\\CompanyAssignments\\Businos\\evaluation_report.csv')

  // Fetch Dashboard Stats & DB updates
  const fetchAllData = async () => {
    try {
      const statsRes = await fetch('/api/stats')
      if (statsRes.ok) {
        const statsData = await statsRes.json()
        setStats(statsData)
      }
      
      const docsRes = await fetch('/api/documents')
      if (docsRes.ok) {
        const docsData = await docsRes.json()
        setDocuments(docsData)
      }

      const logsRes = await fetch('/api/audit-logs')
      if (logsRes.ok) {
        const logsData = await logsRes.json()
        setAuditLogs(logsData)
      }

      const bankRes = await fetch('/api/answer-bank')
      if (bankRes.ok) {
        const bankData = await bankRes.json()
        setAnswerBank(bankData)
      }
    } catch (e) {
      console.error("Error fetching data:", e)
    }
  }

  useEffect(() => {
    if (loggedIn) {
      fetchAllData()
    }
  }, [loggedIn])

  // Mock SSO Login Process
  const handleSSOLogin = () => {
    setLoadingSSO(true)
    setTimeout(() => {
      setLoadingSSO(false)
      setLoggedIn(true)
    }, 1500)
  }

  // Handle Query Submission
  const handleAskQuestion = async (e) => {
    e.preventDefault()
    if (!query.trim()) return
    
    setCopilotLoading(true)
    setCopilotResult(null)
    
    try {
      const res = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: query, top_k: 6 })
      })
      if (res.ok) {
        const data = await res.json()
        setCopilotResult(data)
        setReviewAnswer(data.answer)
        setReviewComment('')
        fetchAllData() // Refresh stats/audit logs
      } else {
        alert("Query failed. Please make sure the backend is running.")
      }
    } catch (err) {
      console.error(err)
      alert("Error querying backend API.")
    } finally {
      setCopilotLoading(false)
    }
  }

  // Submit Review from Copilot
  const handleSubmitReview = async (logId, action) => {
    setSubmittingReview(true)
    try {
      const res = await fetch(`/api/audit-logs/${logId}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: action,
          comment: reviewComment,
          final_answer: reviewAnswer
        })
      })
      if (res.ok) {
        alert(`Answer successfully saved to Answer Bank as '${action}'!`)
        // Clear copilot result or update it
        if (copilotResult && copilotResult.id === logId) {
          setCopilotResult(null)
        }
        fetchAllData()
      } else {
        alert("Failed to submit review.")
      }
    } catch (err) {
      console.error(err)
    } finally {
      setSubmittingReview(false)
    }
  }

  // Submit Review directly from Review tab
  const handlePanelReview = async (logId, action, comment, finalAns) => {
    try {
      const res = await fetch(`/api/audit-logs/${logId}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: action,
          comment: comment,
          final_answer: finalAns
        })
      })
      if (res.ok) {
        fetchAllData()
      } else {
        alert("Failed to submit review.")
      }
    } catch (err) {
      console.error(err)
    }
  }

  // Trigger Dataset Directory Ingestion
  const handleIngestion = async () => {
    setIngesting(true)
    setIngestResult(null)
    try {
      const res = await fetch(`/api/ingest-directory?directory_path=${encodeURIComponent(ingestPath)}`, {
        method: 'POST'
      })
      if (res.ok) {
        const data = await res.json()
        setIngestResult(data)
        fetchAllData()
      } else {
        alert("Ingestion failed. Ensure directory path exists.")
      }
    } catch (err) {
      console.error(err)
    } finally {
      setIngesting(false)
    }
  }

  // Trigger Evaluation Harness
  const handleRunEvaluation = async () => {
    setEvaluating(true)
    setEvalResult(null)
    try {
      const res = await fetch(`/api/run-evaluation?dataset_path=${encodeURIComponent(evalPath)}&report_path=${encodeURIComponent(evalOutPath)}`, {
        method: 'POST'
      })
      if (res.ok) {
        const data = await res.json()
        setEvalResult(data)
        fetchAllData()
      } else {
        alert("Evaluation run failed. Check directory and files.")
      }
    } catch (err) {
      console.error(err)
    } finally {
      setEvaluating(false)
    }
  }

  // Batch CSV Upload Handler
  const handleBatchFileChange = (e) => {
    setBatchFile(e.target.files[0])
  }

  const handleBatchSubmit = async (e) => {
    e.preventDefault()
    if (!batchFile) return
    
    setBatchLoading(true)
    setBatchResults([])
    
    const formData = new FormData()
    formData.append("file", batchFile)
    
    try {
      const res = await fetch('/api/batch-process', {
        method: 'POST',
        body: formData
      })
      if (res.ok) {
        const data = await res.json()
        setBatchResults(data.results)
        fetchAllData()
      } else {
        alert("Batch processing failed.")
      }
    } catch (err) {
      console.error(err)
    } finally {
      setBatchLoading(false)
    }
  }

  // Delete entry from Answer Bank
  const handleDeleteAnswer = async (id) => {
    if (!confirm("Are you sure you want to remove this answer from the reusable bank?")) return
    try {
      const res = await fetch(`/api/answer-bank/${id}`, {
        method: 'DELETE'
      })
      if (res.ok) {
        fetchAllData()
      }
    } catch (err) {
      console.error(err)
    }
  }

  // Simulated SSO Login Screen
  if (!loggedIn) {
    return (
      <div className="login-wrapper">
        <div className="login-card glass-card">
          <div className="login-logo">🧭</div>
          <h1 className="login-title">Northstar</h1>
          <p className="login-subtitle">Enterprise AI Workflow Copilot</p>
          <div className="form-group" style={{ textAlign: 'left', marginBottom: '24px' }}>
            <label className="form-label">Enterprise Identity Provider</label>
            <input type="text" className="text-input" value="SAML 2.0 SSO (Default: okta-northstar-idp)" disabled />
          </div>
          <button className="btn btn-primary" style={{ width: '100%' }} onClick={handleSSOLogin} disabled={loadingSSO}>
            {loadingSSO ? (
              <>
                <Loader2 className="spinner" style={{ width: '18px', height: '18px' }} />
                Redirecting and Authenticating...
              </>
            ) : (
              <>
                <Lock size={18} />
                Sign In with SAML SSO
              </>
            )}
          </button>
          <div style={{ marginTop: '16px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            This simulated login mirrors production SAML SSO redirection requirements.
          </div>
        </div>
      </div>
    )
  }

  // Helper to color badge based on risk level
  const getRiskBadge = (level) => {
    if (level === 'high') return <span className="badge badge-high">High Risk</span>
    if (level === 'medium') return <span className="badge badge-medium">Med Risk</span>
    return <span className="badge badge-low">Low Risk</span>
  }

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header">
        <div className="brand-container">
          <span className="brand-logo">🧭</span>
          <div>
            <h1 className="brand-title">Northstar</h1>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>AI Workflow Copilot</p>
          </div>
          <span className="brand-badge">Enterprise Edition</span>
        </div>
        
        {/* Navigation Tabs */}
        <nav className="nav-tabs">
          <button className={`tab-btn ${activeTab === 'dashboard' ? 'active' : ''}`} onClick={() => setActiveTab('dashboard')}>
            <BarChart3 size={16} /> Dashboard
          </button>
          <button className={`tab-btn ${activeTab === 'documents' ? 'active' : ''}`} onClick={() => setActiveTab('documents')}>
            <Database size={16} /> Knowledge base
          </button>
          <button className={`tab-btn ${activeTab === 'copilot' ? 'active' : ''}`} onClick={() => setActiveTab('copilot')}>
            <Compass size={16} /> Interactive Copilot
          </button>
          <button className={`tab-btn ${activeTab === 'batch' ? 'active' : ''}`} onClick={() => setActiveTab('batch')}>
            <Layers size={16} /> Batch Queries
          </button>
          <button className={`tab-btn ${activeTab === 'reviews' ? 'active' : ''}`} onClick={() => setActiveTab('reviews')}>
            <UserCheck size={16} /> Human Review ({auditLogs.filter(l => l.reviewer_action === 'pending').length})
          </button>
          <button className={`tab-btn ${activeTab === 'evaluation' ? 'active' : ''}`} onClick={() => setActiveTab('evaluation')}>
            <Shield size={16} /> Eval Harness
          </button>
        </nav>
      </header>

      {/* Main Body Tabs */}
      <main style={{ paddingBottom: '40px' }}>
        
        {/* Tab 1: Dashboard */}
        {activeTab === 'dashboard' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            
            {/* Stats Metrics Grid */}
            <div className="grid-3">
              <div className="glass-card stat-card">
                <div className="stat-icon"><FileText /></div>
                <div>
                  <div className="stat-val">{stats?.total_documents || 0}</div>
                  <div className="stat-label">Ingested Files</div>
                </div>
              </div>
              
              <div className="glass-card stat-card">
                <div className="stat-icon" style={{ backgroundColor: 'rgba(139, 92, 246, 0.1)', color: 'var(--secondary)' }}><HelpCircle /></div>
                <div>
                  <div className="stat-val">{stats?.total_queries || 0}</div>
                  <div className="stat-label">Total Diligence Queries</div>
                </div>
              </div>
              
              <div className="glass-card stat-card">
                <div className="stat-icon" style={{ backgroundColor: 'rgba(16, 185, 129, 0.1)', color: 'var(--success)' }}><CheckCircle /></div>
                <div>
                  <div className="stat-val">{answerBank.length}</div>
                  <div className="stat-label">Approved Answer Bank</div>
                </div>
              </div>
            </div>

            {/* Dashboard Graphs Area */}
            <div className="grid-2">
              <div className="glass-card">
                <h3 style={{ marginBottom: '16px' }}>System Latency Profile (Average)</h3>
                <div style={{ width: '100%', height: '240px' }}>
                  {stats ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={[
                        { name: 'Retrieval', value: stats.avg_retrieval_latency_ms },
                        { name: 'LLM Generation', value: stats.avg_generation_latency_ms }
                      ]}>
                        <defs>
                          <linearGradient id="primaryGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor="#0ea5e9" />
                            <stop offset="100%" stopColor="#2563eb" />
                          </linearGradient>
                        </defs>
                        <XAxis dataKey="name" stroke="#94a3b8" />
                        <YAxis stroke="#94a3b8" label={{ value: 'ms', angle: -90, position: 'insideLeft', fill: '#94a3b8' }} />
                        <Tooltip contentStyle={{ backgroundColor: 'rgba(15, 23, 42, 0.95)', border: '1px solid rgba(255,255,255,0.1)', color: '#fff' }} />
                        <Bar dataKey="value" fill="url(#primaryGrad)" radius={[8, 8, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  ) : (
                    <div style={{ display: 'flex', height: '100%', alignItems: 'center', justifyContent: 'center' }}>Loading...</div>
                  )}
                </div>
              </div>

              <div className="glass-card">
                <h3 style={{ marginBottom: '16px' }}>Risk Assessment Distribution</h3>
                <div style={{ display: 'flex', alignItems: 'center', height: '240px' }}>
                  <div style={{ width: '50%', height: '100%' }}>
                    {stats ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie 
                            data={[
                              { name: 'Low', value: stats.risk_distribution.low },
                              { name: 'Medium', value: stats.risk_distribution.medium },
                              { name: 'High', value: stats.risk_distribution.high }
                            ]}
                            cx="50%" cy="50%" innerRadius={50} outerRadius={70} 
                            paddingAngle={5} dataKey="value"
                          >
                            <Cell fill="#10b981" />
                            <Cell fill="#f59e0b" />
                            <Cell fill="#ef4444" />
                          </Pie>
                        </PieChart>
                      </ResponsiveContainer>
                    ) : (
                      <div>Loading...</div>
                    )}
                  </div>
                  <div style={{ width: '50%', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#10b981' }}></span>
                      <span>Low Risk: {stats?.risk_distribution.low || 0}</span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#f59e0b' }}></span>
                      <span>Medium Risk: {stats?.risk_distribution.medium || 0}</span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#ef4444' }}></span>
                      <span>High Risk (SLA/Cert): {stats?.risk_distribution.high || 0}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Audit Trail List */}
            <div className="glass-card">
              <h3 style={{ marginBottom: '16px' }}>Audit Trail & Execution Log</h3>
              <div style={{ overflowX: 'auto' }}>
                <table className="log-table">
                  <thead>
                    <tr>
                      <th>Timestamp</th>
                      <th>Question</th>
                      <th>Model</th>
                      <th>Latency</th>
                      <th>Risk</th>
                      <th>Review Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats?.recent_logs.length > 0 ? (
                      stats.recent_logs.map((log) => (
                        <tr key={log.id}>
                          <td style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>{log.timestamp}</td>
                          <td style={{ fontWeight: '500', maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{log.question}</td>
                          <td><span style={{ color: 'var(--text-secondary)' }}>{log.model_used}</span></td>
                          <td>{log.total_latency} ms</td>
                          <td>{getRiskBadge(log.risk_level)}</td>
                          <td>
                            {log.reviewer_action === 'pending' ? (
                              <span style={{ color: 'var(--warning)', fontSize: '0.85rem' }}>⏳ Review Pending</span>
                            ) : log.reviewer_action === 'approved' ? (
                              <span style={{ color: 'var(--success)', fontSize: '0.85rem' }}>✅ Approved</span>
                            ) : log.reviewer_action === 'edited' ? (
                              <span style={{ color: 'var(--info)', fontSize: '0.85rem' }}>✏️ Edited & Approved</span>
                            ) : (
                              <span style={{ color: 'var(--danger)', fontSize: '0.85rem' }}>❌ Rejected</span>
                            )}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan="6" style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '24px' }}>
                          No queries logged yet. Ask a question or ingest documents first.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* Tab 2: Document Knowledge */}
        {activeTab === 'documents' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            
            {/* Auto Ingest Settings */}
            <div className="glass-card">
              <h3>Ingest Candidate Dataset Folder</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', margin: '8px 0 20px 0' }}>
                Northstar RAG relies on parsing files from the candidate pack. Point the tool to the dataset path to parse, chunk, and embed them.
              </p>
              
              <div className="form-group">
                <label className="form-label">Absolute Directory Path</label>
                <input 
                  type="text" 
                  className="text-input" 
                  value={ingestPath} 
                  onChange={(e) => setIngestPath(e.target.value)} 
                />
              </div>
              
              <button className="btn btn-primary" onClick={handleIngestion} disabled={ingesting}>
                {ingesting ? (
                  <>
                    <Loader2 className="spinner" style={{ width: '18px', height: '18px' }} />
                    Parsing and Embedding Documents...
                  </>
                ) : (
                  <>
                    <Database size={18} />
                    Load & Ingest pack
                  </>
                )}
              </button>

              {ingestResult && (
                <div style={{ marginTop: '20px', padding: '16px', background: 'rgba(16, 185, 129, 0.05)', border: '1px solid var(--success)', borderRadius: '8px' }}>
                  <h4 style={{ color: 'var(--success)', marginBottom: '8px' }}>Ingestion Completed!</h4>
                  <p style={{ fontSize: '0.9rem' }}>Successfully processed and vectorized <strong>{ingestResult.ingested_count}</strong> files.</p>
                  <ul style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '8px', listStyleType: 'circle', paddingLeft: '20px' }}>
                    {ingestResult.ingested_files.map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                  {ingestResult.errors.length > 0 && (
                    <div style={{ marginTop: '12px', color: 'var(--danger)', fontSize: '0.8rem' }}>
                      <strong>Errors encountered:</strong>
                      {ingestResult.errors.map((e, idx) => (
                        <div key={idx}>{e}</div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Ingested Documents Library */}
            <div className="glass-card">
              <h3>Ingested Document Library</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: '4px 0 16px 0' }}>
                Each document lists its parsed metadata, hierarchy rank, and release version.
              </p>
              
              {documents.length > 0 ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {documents.map((doc) => (
                    <div key={doc.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '16px', background: 'rgba(255, 255, 255, 0.02)', border: '1px solid var(--border-color)', borderRadius: '8px' }}>
                      <div>
                        <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          📄 {doc.filename}
                          <span style={{ fontSize: '0.7rem', padding: '2px 6px', background: 'rgba(14,165,233,0.1)', color: 'var(--primary)', border: '1px solid rgba(14,165,233,0.2)', borderRadius: '4px' }}>
                            Rank {doc.metadata.hierarchy_rank}: {doc.metadata.hierarchy_name}
                          </span>
                        </h4>
                        <div style={{ display: 'flex', gap: '16px', fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '6px' }}>
                          <span>Version: {doc.metadata.version}</span>
                          <span>Effective: {doc.metadata.effective_date}</span>
                          <span>Owner: {doc.metadata.owner}</span>
                        </div>
                      </div>
                      <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                        Loaded: {doc.uploaded_at.split(' ')[0]}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div style={{ textAlign: 'center', padding: '40px', color: 'var(--text-muted)' }}>
                  No documents in library yet. Trigger ingestion above.
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab 3: Interactive Copilot */}
        {activeTab === 'copilot' && (
          <div className="grid-copilot">
            
            {/* Ask & Response Area */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
              <div className="glass-card">
                <h3>Ask Copilot a Diligence Question</h3>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: '4px 0 16px 0' }}>
                  Enter questions relating to security policy, SLAs, model training, or pricing.
                </p>
                
                <form onSubmit={handleAskQuestion}>
                  <div className="form-group">
                    <input 
                      type="text" 
                      className="text-input" 
                      placeholder="e.g., Do you support SAML 2.0 SSO?"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                    />
                  </div>
                  
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <button type="submit" className="btn btn-primary" disabled={copilotLoading}>
                      {copilotLoading ? (
                        <>
                          <Loader2 className="spinner" style={{ width: '18px', height: '18px' }} />
                          Formulating Grounded Answer...
                        </>
                      ) : (
                        <>
                          <Send size={16} /> Submit Query
                        </>
                      )}
                    </button>
                    {copilotResult && (
                      <button type="button" className="btn btn-secondary" onClick={() => setShowRawJson(!showRawJson)}>
                        {showRawJson ? "Show Formatted Response" : "View Raw JSON"}
                      </button>
                    )}
                  </div>
                </form>
              </div>

              {copilotResult && (
                showRawJson ? (
                  <div className="glass-card">
                    <h3>Raw API JSON Schema</h3>
                    <pre style={{ background: '#030712', padding: '16px', borderRadius: '8px', overflowX: 'auto', fontSize: '0.8rem', color: '#10b981', border: '1px solid var(--border-color)' }}>
                      {JSON.stringify(copilotResult, null, 2)}
                    </pre>
                  </div>
                ) : (
                  <div className="glass-card" style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                    
                    {/* Header Details */}
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border-color)', paddingBottom: '12px' }}>
                      <h3 style={{ color: 'var(--primary)' }}>Grounded Copilot Answer</h3>
                      <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                        <span>Confidence: <strong>{Math.round(copilotResult.confidence_score * 100)}%</strong></span>
                        {getRiskBadge(copilotResult.risk_level)}
                      </div>
                    </div>

                    {/* Answer text */}
                    <div>
                      <p style={{ fontSize: '1.05rem', lineHeight: '1.6', color: '#f8fafc' }}>
                        {copilotResult.answer}
                      </p>
                    </div>

                    {/* Citations */}
                    {copilotResult.source_citations?.length > 0 && (
                      <div>
                        <h4 style={{ fontSize: '0.9rem', marginBottom: '8px', color: 'var(--text-secondary)' }}>Source Citations</h4>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                          {copilotResult.source_citations.map((cite, i) => (
                            <span key={i} style={{ fontSize: '0.75rem', padding: '4px 8px', background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border-color)', borderRadius: '4px', color: 'var(--text-secondary)' }}>
                              📌 {cite}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Warnings & Review Trigger Details */}
                    {copilotResult.requires_human_review && (
                      <div style={{ padding: '14px', background: 'rgba(245, 158, 11, 0.05)', border: '1px solid var(--warning)', borderRadius: '8px' }}>
                        <h4 style={{ color: 'var(--warning)', display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.9rem', marginBottom: '4px' }}>
                          <AlertTriangle size={16} /> Human Review Mandatory
                        </h4>
                        <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                          Reason: <strong>{copilotResult.reason_for_review}</strong>
                        </p>
                      </div>
                    )}

                    {/* Assumptions & Missing Info */}
                    <div className="grid-2" style={{ borderTop: '1px solid var(--border-color)', paddingTop: '16px' }}>
                      <div>
                        <h4 style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '6px' }}>Assumptions Made</h4>
                        {copilotResult.assumptions?.length > 0 ? (
                          <ul style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', paddingLeft: '20px' }}>
                            {copilotResult.assumptions.map((item, idx) => <li key={idx}>{item}</li>)}
                          </ul>
                        ) : <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>None</span>}
                      </div>

                      <div>
                        <h4 style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '6px' }}>Missing Information</h4>
                        {copilotResult.missing_information?.length > 0 ? (
                          <ul style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', paddingLeft: '20px' }}>
                            {copilotResult.missing_information.map((item, idx) => <li key={idx}>{item}</li>)}
                          </ul>
                        ) : <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>None</span>}
                      </div>
                    </div>

                    {/* Human-in-the-loop actions section */}
                    {copilotResult.requires_human_review && (
                      <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: '16px', background: 'rgba(255,255,255,0.01)', padding: '16px', borderRadius: '8px' }}>
                        <h4 style={{ fontSize: '0.9rem', marginBottom: '12px' }}>Review and Store to Reuse Answer Bank</h4>
                        
                        <div className="form-group">
                          <label className="form-label">Reviewer Comments / Audit Log Note</label>
                          <input 
                            type="text" 
                            className="text-input" 
                            placeholder="Add reason for approval, e.g. Confirmed with legal director" 
                            value={reviewComment}
                            onChange={(e) => setReviewComment(e.target.value)}
                          />
                        </div>

                        <div className="form-group">
                          <label className="form-label">Edit Answer if necessary</label>
                          <textarea 
                            className="textarea-input"
                            value={reviewAnswer}
                            onChange={(e) => setReviewAnswer(e.target.value)}
                          />
                        </div>

                        <div style={{ display: 'flex', gap: '12px' }}>
                          <button className="btn btn-primary" onClick={() => handleSubmitReview(copilotResult.id || stats?.recent_logs[0]?.id, 'approved')} disabled={submittingReview}>
                            Approve & Save to Reuse
                          </button>
                          <button className="btn btn-secondary" onClick={() => handleSubmitReview(copilotResult.id || stats?.recent_logs[0]?.id, 'edited')} disabled={submittingReview}>
                            Save as Edited
                          </button>
                          <button className="btn btn-danger" onClick={() => handleSubmitReview(copilotResult.id || stats?.recent_logs[0]?.id, 'rejected')} disabled={submittingReview}>
                            Reject
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                )
              )}
            </div>

            {/* Sidebar: Retrieved Chunk Contexts */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
              <div className="glass-card">
                <h3>Retrieved Context Passages</h3>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: '4px 0 16px 0' }}>
                  Sources sorted by hierarchical similarity score.
                </p>
                
                {copilotResult?.retrieved_sources?.length > 0 ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', maxHeight: '550px', overflowY: 'auto', paddingRight: '4px' }}>
                    {copilotResult.retrieved_sources.map((src, idx) => (
                      <div key={idx} className="citation-box" style={{ margin: 0 }}>
                        <div className="citation-header">
                          <span>{src.filename}</span>
                          <span style={{ fontSize: '0.75rem', background: 'rgba(59,130,246,0.1)', padding: '2px 6px', borderRadius: '4px' }}>
                            Score: {src.adjusted} ({src.hierarchy})
                          </span>
                        </div>
                        <p className="citation-text" style={{ fontSize: '0.82rem' }}>{src.text}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div style={{ textAlign: 'center', padding: '40px', color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                    Context passages will load here once a query is submitted.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Tab 4: Batch Processing */}
        {activeTab === 'batch' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <div className="glass-card">
              <h3>Batch Question Processing</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', margin: '8px 0 20px 0' }}>
                Upload a CSV question set containing multiple compliance questions (e.g. `14_visible_question_set.csv`).
              </p>
              
              <form onSubmit={handleBatchSubmit}>
                <div className="form-group">
                  <label className="form-label">Choose CSV File</label>
                  <input type="file" accept=".csv" className="text-input" onChange={handleBatchFileChange} />
                </div>
                
                <button type="submit" className="btn btn-primary" disabled={batchLoading || !batchFile}>
                  {batchLoading ? (
                    <>
                      <Loader2 className="spinner" style={{ width: '18px', height: '18px' }} />
                      Batch Processing Questions...
                    </>
                  ) : (
                    <>
                      <Layers size={18} /> Process Batch Set
                    </>
                  )}
                </button>
              </form>
            </div>

            {batchResults.length > 0 && (
              <div className="glass-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                  <h3>Processed Batch Results ({batchResults.length})</h3>
                  <button className="btn btn-secondary" onClick={() => {
                    const csvContent = "data:text/csv;charset=utf-8," 
                      + ["Question,Answer,Confidence,Risk,Requires Review,Citations"].join(",") + "\n"
                      + batchResults.map(r => `"${r.question.replace(/"/g, '""')}","${r.answer.replace(/"/g, '""')}",${r.confidence_score},${r.risk_level},${r.requires_human_review},"${r.source_citations.replace(/"/g, '""')}"`).join("\n");
                    const encodedUri = encodeURI(csvContent);
                    const link = document.createElement("a");
                    link.setAttribute("href", encodedUri);
                    link.setAttribute("download", "batch_results.csv");
                    document.body.appendChild(link);
                    link.click();
                  }}>
                    Export as CSV
                  </button>
                </div>
                
                <div style={{ overflowX: 'auto' }}>
                  <table className="log-table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Question</th>
                        <th>Confidence</th>
                        <th>Risk</th>
                        <th>Requires Review</th>
                        <th>Answer Snippet</th>
                      </tr>
                    </thead>
                    <tbody>
                      {batchResults.map((res) => (
                        <tr key={res.index}>
                          <td>{res.index}</td>
                          <td style={{ fontWeight: '500', maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{res.question}</td>
                          <td>{Math.round(res.confidence_score * 100)}%</td>
                          <td>{getRiskBadge(res.risk_level)}</td>
                          <td>{res.requires_human_review ? "⚠️ YES" : "✅ NO"}</td>
                          <td style={{ color: 'var(--text-secondary)', maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{res.answer}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab 5: Human Review Panel */}
        {activeTab === 'reviews' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <div className="glass-card">
              <h3>Pending Compliance Approvals</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: '4px 0 16px 0' }}>
                Each question was automatically flagged because it involves contractual commitments, SLAs, or security certifications. Review, edit, and approve them.
              </p>
              
              {auditLogs.filter(l => l.reviewer_action === 'pending').length > 0 ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                  {auditLogs.filter(l => l.reviewer_action === 'pending').map((log) => {
                    // Create local states for editing this specific item
                    return (
                      <PendingReviewCard 
                        key={log.id} 
                        log={log} 
                        onReview={handlePanelReview} 
                      />
                    )
                  })}
                </div>
              ) : (
                <div style={{ textAlign: 'center', padding: '40px', color: 'var(--text-muted)' }}>
                  🎉 No pending reviews! All compliance and RFP answers are cleared.
                </div>
              )}
            </div>

            {/* Curated Reusable Answer Bank */}
            <div className="glass-card">
              <h3>Approved Reuse Answer Bank</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', margin: '4px 0 16px 0' }}>
                These verified answers will automatically override LLM generation for exact question matches, enforcing enterprise response consistency.
              </p>
              
              {answerBank.length > 0 ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {answerBank.map((item) => (
                    <div key={item.id} style={{ padding: '16px', background: 'rgba(255, 255, 255, 0.02)', border: '1px solid var(--border-color)', borderRadius: '8px' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                        <h4 style={{ color: 'var(--primary)', fontSize: '0.95rem' }}>Q: {item.question}</h4>
                        <button className="btn btn-danger" style={{ padding: '6px 12px', fontSize: '0.75rem' }} onClick={() => handleDeleteAnswer(item.id)}>
                          <Trash2 size={12} /> Remove
                        </button>
                      </div>
                      <p style={{ fontSize: '0.9rem', color: '#f8fafc', lineHeight: '1.5', marginBottom: '8px' }}>{item.approved_answer}</p>
                      <div style={{ display: 'flex', gap: '16px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        <span>Approved Date: {item.approval_date}</span>
                        <span>Approver: {item.approved_by}</span>
                        {item.notes && <span>Notes: {item.notes}</span>}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-muted)' }}>
                  Answer Bank is currently empty. Approve answers in review to add them.
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab 6: Evaluation Harness */}
        {activeTab === 'evaluation' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            <div className="glass-card">
              <h3>RAG Evaluation & Regression Harness</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', margin: '8px 0 20px 0' }}>
                Run the test harness across the 25 compliance scenarios. The system evaluates itself against critical traps: zero-downtime promises, HIPAA certifications, region matches, and credential redactions.
              </p>
              
              <div className="grid-2">
                <div className="form-group">
                  <label className="form-label">Visible Question Set CSV</label>
                  <input type="text" className="text-input" value={evalPath} onChange={(e) => setEvalPath(e.target.value)} />
                </div>
                <div className="form-group">
                  <label className="form-label">Output Evaluation Report CSV</label>
                  <input type="text" className="text-input" value={evalOutPath} onChange={(e) => setEvalOutPath(e.target.value)} />
                </div>
              </div>

              <button className="btn btn-primary" onClick={handleRunEvaluation} disabled={evaluating}>
                {evaluating ? (
                  <>
                    <Loader2 className="spinner" style={{ width: '18px', height: '18px' }} />
                    Running Regression Evaluation...
                  </>
                ) : (
                  <>
                    <PlayCircle size={18} /> Execute Test Suite
                  </>
                )}
              </button>
            </div>

            {evalResult && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                {/* Eval Summary */}
                <div className="glass-card grid-3" style={{ background: 'rgba(14, 165, 233, 0.03)' }}>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: '2.5rem', fontWeight: '800', fontFamily: 'var(--font-display)', color: 'var(--primary)' }}>
                      {evalResult.total_evaluated}
                    </div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Total Evaluated</div>
                  </div>
                  
                  <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: '2.5rem', fontWeight: '800', fontFamily: 'var(--font-display)', color: 'var(--success)' }}>
                      {evalResult.passed}
                    </div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Passed Checks</div>
                  </div>

                  <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: '2.5rem', fontWeight: '800', fontFamily: 'var(--font-display)', color: evalResult.failed > 0 ? 'var(--danger)' : 'var(--success)' }}>
                      {Math.round(evalResult.pass_rate * 100)}%
                    </div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Pass Rate</div>
                  </div>
                </div>

                {/* Eval Results Details */}
                <div className="glass-card">
                  <h3>Evaluation Suite Details</h3>
                  <div style={{ overflowX: 'auto', marginTop: '16px' }}>
                    <table className="log-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Question</th>
                          <th>Scenario</th>
                          <th>Risk</th>
                          <th>Auto Check</th>
                          <th>Validation Notes</th>
                        </tr>
                      </thead>
                      <tbody>
                        {evalResult.results.map((res) => (
                          <tr key={res.question_id}>
                            <td style={{ color: 'var(--text-muted)' }}>{res.question_id}</td>
                            <td style={{ fontWeight: '500', maxWidth: '220px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={res.question}>
                              {res.question}
                            </td>
                            <td><span style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>{res.scenario_type}</span></td>
                            <td>{getRiskBadge(res.risk_level)}</td>
                            <td>
                              {res.status === 'PASS' ? (
                                <span style={{ color: 'var(--success)', fontWeight: 'bold' }}>✅ PASS</span>
                              ) : (
                                <span style={{ color: 'var(--danger)', fontWeight: 'bold' }}>❌ FAIL</span>
                              )}
                            </td>
                            <td style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', maxWidth: '280px', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                              {res.notes}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  )
}

// Sub-component for individual review card in reviews tab
function PendingReviewCard({ log, onReview }) {
  const [editedAnswer, setEditedAnswer] = useState(log.answer)
  const [comment, setComment] = useState('')
  const [showSources, setShowSources] = useState(false)

  return (
    <div style={{ padding: '20px', background: 'rgba(255, 255, 255, 0.01)', border: '1px solid var(--border-color)', borderRadius: '12px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
        <h4 style={{ color: 'var(--warning)', fontSize: '1rem' }}>Review Pending for Log #{log.id}</h4>
        <div style={{ display: 'flex', gap: '8px' }}>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Confidence: {Math.round(log.confidence_score * 100)}%</span>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{log.timestamp}</span>
        </div>
      </div>
      
      <p style={{ fontWeight: '600', marginBottom: '8px', fontSize: '0.95rem' }}>Q: {log.question}</p>
      
      <div style={{ padding: '12px', background: 'rgba(245, 158, 11, 0.04)', borderLeft: '3px solid var(--warning)', borderRadius: '4px', fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '16px' }}>
        <strong>Escalation Reason:</strong> {log.reason_for_review}
      </div>

      <div className="form-group">
        <label className="form-label">Proposed Answer</label>
        <textarea 
          className="textarea-input"
          value={editedAnswer}
          onChange={(e) => setEditedAnswer(e.target.value)}
        />
      </div>

      <div className="form-group">
        <label className="form-label">Review Comment</label>
        <input 
          type="text" 
          className="text-input" 
          placeholder="Reason for approval/edit" 
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', gap: '12px' }}>
          <button className="btn btn-primary" style={{ padding: '8px 16px', fontSize: '0.85rem' }} onClick={() => onReview(log.id, 'approved', comment, editedAnswer)}>
            Approve & Save
          </button>
          <button className="btn btn-secondary" style={{ padding: '8px 16px', fontSize: '0.85rem' }} onClick={() => onReview(log.id, 'edited', comment, editedAnswer)}>
            Approve as Edited
          </button>
          <button className="btn btn-danger" style={{ padding: '8px 16px', fontSize: '0.85rem' }} onClick={() => onReview(log.id, 'rejected', comment, editedAnswer)}>
            Reject
          </button>
        </div>

        <button className="btn btn-secondary" style={{ padding: '8px 16px', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '4px' }} onClick={() => setShowSources(!showSources)}>
          <HelpCircle size={14} /> {showSources ? "Hide Sources" : "View Sources"}
        </button>
      </div>

      {showSources && log.retrieved_sources?.length > 0 && (
        <div style={{ marginTop: '16px', display: 'flex', flexDirection: 'column', gap: '10px', maxHeight: '250px', overflowY: 'auto' }}>
          {log.retrieved_sources.map((src, i) => (
            <div key={i} className="citation-box" style={{ margin: 0, padding: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--primary)', marginBottom: '4px', fontWeight: 'bold' }}>
                <span>{src.doc}</span>
              </div>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: '1.4' }}>{src.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
