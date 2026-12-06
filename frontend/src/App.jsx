
import { useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import "./App.css";

// ==========================================
// CONFIGURATION
// ==========================================

const API_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// ==========================================
// HELPER FUNCTIONS
// ==========================================

function normalizeMarkdown(content = "") {
  return String(content).replace(/\\([*_`])/g, "$1");
}

async function readApiResponse(response) {
  let data;

  try {
    data = await response.json();
  } catch {
    throw new Error("The backend returned an invalid response.");
  }

  if (!response.ok) {
    throw new Error(
      data.detail || data.message || "Something went wrong."
    );
  }

  return data;
}

function getFileType(filename = "") {
  const extension = filename.split(".").pop().toLowerCase();

  if (extension === "pdf") return "PDF";
  if (extension === "docx") return "DOC";

  return extension.toUpperCase() || "FILE";
}

function groupCitations(citations = []) {
  const grouped = {};

  citations.forEach((citation) => {
    const filename = citation.filename || "Source document";

    if (!grouped[filename]) {
      grouped[filename] = {
        filename,
        pages: [],
      };
    }

    if (
      citation.page_number !== null &&
      citation.page_number !== undefined &&
      !grouped[filename].pages.includes(citation.page_number)
    ) {
      grouped[filename].pages.push(citation.page_number);
    }
  });

  return Object.values(grouped);
}

function formatSimilarityScore(score) {
  const numericScore = Number(score);

  if (!Number.isFinite(numericScore)) {
    return "Unavailable";
  }

  return `${(numericScore * 100).toFixed(2)}%`;
}

function formatPublishedDate(date) {
  if (!date) return null;

  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) {
    return String(date);
  }

  return parsedDate.toLocaleDateString();
}

function isValidExternalUrl(url) {
  try {
    const parsedUrl = new URL(url);

    return (
      parsedUrl.protocol === "https:" ||
      parsedUrl.protocol === "http:"
    );
  } catch {
    return false;
  }
}

// ==========================================
// ROUTE BADGE
// ==========================================

function RouteBadge({ route }) {
  if (!route) return null;

  const routeDetails = {
    documents: {
      label: "Document Search",
      className: "route-documents",
    },
    web: {
      label: "Web Search",
      className: "route-web",
    },
    neither: {
      label: "No Search",
      className: "route-neither",
    },
  };

  const details = routeDetails[route];

  if (!details) return null;

  return (
    <div className={`route-badge ${details.className}`}>
      <span aria-hidden="true">
        {route === "documents"
          ? "▤"
          : route === "web"
            ? "◎"
            : "⊘"}
      </span>
      {details.label}
    </div>
  );
}

// ==========================================
// WEB SOURCES
// ==========================================

function WebSources({ sources = [] }) {
  if (!Array.isArray(sources) || sources.length === 0) {
    return null;
  }

  return (
    <div className="web-sources">
      <div className="web-sources-heading">
        <span aria-hidden="true">◎</span>
        Web Sources
        <span className="web-source-count">{sources.length}</span>
      </div>

      <p className="web-sources-description">
        External sources used for this answer. These are separate
        from your uploaded document citations.
      </p>

      <div className="web-sources-list">
        {sources.map((source, index) => {
          const title = source.title || `Web source ${index + 1}`;
          const publishedDate = formatPublishedDate(
            source.published_date
          );

          return (
            <div
              className="web-source-item"
              key={`${source.url || title}-${index}`}
            >
              <span className="web-source-number">
                {index + 1}
              </span>

              <div className="web-source-information">
                <strong>{title}</strong>

                {publishedDate && (
                  <span>
                    Published: {publishedDate}
                  </span>
                )}

                {isValidExternalUrl(source.url) ? (
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Visit source ↗
                  </a>
                ) : (
                  <span className="web-source-unavailable">
                    Source link unavailable
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ==========================================
// SIDEBAR NAVIGATION
// ==========================================

function NavigationItem({ icon, label, active, onClick }) {
  return (
    <button
      className={`nav-item ${active ? "active" : ""}`}
      onClick={onClick}
      type="button"
    >
      <span className="nav-icon">{icon}</span>
      <span>{label}</span>

      {active && <span className="nav-active-indicator" />}
    </button>
  );
}

// ==========================================
// DOCUMENT UPLOAD
// ==========================================

function UploadPanel({
  file,
  setFile,
  uploading,
  uploadMessage,
  handleUpload,
}) {
  const fileInputRef = useRef(null);

  function handleFileChange(event) {
    const selectedFile = event.target.files?.[0];

    if (!selectedFile) return;

    const validExtension = /\.(pdf|docx)$/i.test(selectedFile.name);

    if (!validExtension) {
      setFile(null);
      event.target.value = "";
      return;
    }

    setFile(selectedFile);
  }

  function handleDrop(event) {
    event.preventDefault();

    const droppedFile = event.dataTransfer.files?.[0];

    if (!droppedFile) return;

    const validExtension = /\.(pdf|docx)$/i.test(droppedFile.name);

    if (validExtension) {
      setFile(droppedFile);
    }
  }

  return (
    <section className="panel upload-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">KNOWLEDGE BASE</span>
          <h2 className="panel-title">Upload documents</h2>

          <p className="panel-description">
            Add company documents to your AI knowledge base.
          </p>
        </div>

        <div className="panel-icon upload-panel-icon">↥</div>
      </div>

      <form onSubmit={handleUpload}>
        <label
          className="drop-zone"
          htmlFor="document-file"
          onDragOver={(event) => event.preventDefault()}
          onDrop={handleDrop}
        >
          <div className="drop-zone-icon">↑</div>

          <h3>{file ? file.name : "Drop your document here"}</h3>

          <p>
            {file
              ? "Your document is ready to upload."
              : "Or click below to browse your files"}
          </p>

          <span className="file-format-label">
            PDF and DOCX supported
          </span>

          <input
            ref={fileInputRef}
            id="document-file"
            className="hidden-file-input"
            type="file"
            accept=".pdf,.docx"
            onChange={handleFileChange}
          />
        </label>

        <div className="upload-actions">
          <button
            type="button"
            className="button button-secondary"
            onClick={() => fileInputRef.current?.click()}
          >
            Browse files
          </button>

          <button
            type="submit"
            className="button button-primary"
            disabled={!file || uploading}
          >
            {uploading ? (
              <>
                <span className="button-spinner" />
                Processing...
              </>
            ) : (
              <>
                <span>↑</span>
                Upload document
              </>
            )}
          </button>
        </div>
      </form>

      {uploadMessage && (
        <div
          className={
            uploadMessage.type === "success"
              ? "feedback-message success-message"
              : "feedback-message error-message"
          }
          role="status"
        >
          <span>
            {uploadMessage.type === "success" ? "✓" : "!"}
          </span>

          {uploadMessage.text}
        </div>
      )}

      <div className="upload-security-note">
        <span>♧</span>
        Documents are processed and indexed for knowledge retrieval.
      </div>
    </section>
  );
}

// ==========================================
// DOCUMENT ITEM
// ==========================================

function DocumentItem({ document }) {
  const fileType = getFileType(document.filename);

  const uploadDate = document.created_at
    ? new Date(document.created_at).toLocaleString()
    : "Date unavailable";

  return (
    <div className="document-item">
      <div
        className={`document-file-icon ${
          fileType === "PDF" ? "pdf-icon" : "docx-icon"
        }`}
      >
        {fileType}
      </div>

      <div className="document-info">
        <strong>{document.filename}</strong>
        <span>Added {uploadDate}</span>
      </div>

      <span className="document-status">
        <span className="status-dot" />
        {document.status || "Indexed"}
      </span>
    </div>
  );
}

// ==========================================
// RETRIEVED CHUNKS
// ==========================================

function RetrievedChunks({ chunks = [], totalCount }) {
  if (!Array.isArray(chunks) || chunks.length === 0) {
    return (
      <section className="retrieved-chunks">
        <div className="retrieved-chunks-heading">
          <div>
            <strong>Retrieved chunks</strong>
            <span>0 chunks fetched</span>
          </div>
        </div>

        <p className="retrieved-chunks-empty">
          No chunks were returned by the retrieval system.
        </p>
      </section>
    );
  }

  return (
    <section className="retrieved-chunks">
      <div className="retrieved-chunks-heading">
        <div>
          <strong>Retrieved chunks</strong>

          <span>
            {totalCount ?? chunks.length} chunks fetched for this question.
            Similarity indicates semantic relevance, not answer accuracy.
          </span>
        </div>
      </div>

      <div className="retrieved-chunks-list">
        {chunks.map((chunk, index) => (
          <details
            className="retrieved-chunk-item"
            key={
              chunk.chunk_id ||
              `${chunk.document_id || "document"}-${
                chunk.chunk_index ?? index
              }`
            }
            open={index === 0}
          >
            <summary className="retrieved-chunk-summary">
              <div className="retrieved-chunk-top">
                <strong>Chunk {index + 1}</strong>

                <span className="similarity-score">
                  Similarity:{" "}
                  {formatSimilarityScore(chunk.similarity_score)}
                </span>
              </div>

              <div className="retrieved-chunk-metadata">
                <span>
                  📄 {chunk.filename || "Unknown document"}
                </span>

                <span>
                  Page: {chunk.page_number ?? "Unavailable"}
                </span>

                <span>
                  Position: {chunk.chunk_index ?? "N/A"}
                </span>
              </div>
            </summary>

            <div className="retrieved-chunk-content">
              <ReactMarkdown>
                {normalizeMarkdown(
                  chunk.content || "No chunk text available."
                )}
              </ReactMarkdown>
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}

// ==========================================
// MAIN APPLICATION
// ==========================================

export default function App() {
  const [activePage, setActivePage] = useState("overview");

  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState(null);

  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [messages, setMessages] = useState([]);

  const [documents, setDocuments] = useState([]);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [documentsError, setDocumentsError] = useState("");
  const [selectedDocumentId, setSelectedDocumentId] = useState("");

  const chatEndRef = useRef(null);

  // Latest assistant response.
  const latestAssistantMessage = [...messages]
    .reverse()
    .find(
      (message) =>
        message.role === "assistant" && !message.error
    );

  const latestRetrievedChunks =
    latestAssistantMessage?.retrievedChunks || [];

  // ========================================
  // FETCH DOCUMENTS
  // ========================================

  const fetchDocuments = useCallback(async () => {
    setDocumentsLoading(true);
    setDocumentsError("");

    try {
      const response = await fetch(`${API_URL}/api/documents`);
      const data = await readApiResponse(response);

      const loadedDocuments = Array.isArray(data.documents)
        ? data.documents
        : [];

      setDocuments(loadedDocuments);

      setSelectedDocumentId((currentId) => {
        if (
          currentId &&
          !loadedDocuments.some(
            (document) => document.id === currentId
          )
        ) {
          return "";
        }

        return currentId;
      });
    } catch (error) {
      setDocumentsError(
        error.message || "Unable to connect to the backend."
      );
    } finally {
      setDocumentsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  // ========================================
  // AUTO-SCROLL CHAT
  // ========================================

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages, asking]);

  // ========================================
  // UPLOAD DOCUMENT
  // ========================================

  async function handleUpload(event) {
    event.preventDefault();

    if (!file || uploading) return;

    setUploading(true);
    setUploadMessage(null);

    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await fetch(
        `${API_URL}/api/documents/upload`,
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await readApiResponse(response);

      const documentName = data.filename || file.name;

      await fetchDocuments();

      setUploadMessage({
        type: "success",
        text: `${documentName} uploaded successfully. ${
          data.chunks_created !== undefined
            ? `${data.chunks_created} chunks created and indexed.`
            : "Document processed successfully."
        }`,
      });

      setFile(null);

      const input = document.getElementById("document-file");

      if (input) {
        input.value = "";
      }
    } catch (error) {
      setUploadMessage({
        type: "error",
        text: error.message || "Unable to connect to the backend.",
      });
    } finally {
      setUploading(false);
    }
  }

  // ========================================
  // ASK QUESTION
  // ========================================

  async function handleAsk(event) {
    event.preventDefault();

    const userQuestion = question.trim();

    if (!userQuestion || asking) return;

    const userMessage = {
      id: Date.now(),
      role: "user",
      content: userQuestion,
    };

    setMessages((previous) => [...previous, userMessage]);

    setQuestion("");
    setAsking(true);

    try {
      const response = await fetch(`${API_URL}/api/ask`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: userQuestion,
          top_k: 10,
          document_id: selectedDocumentId || null,
        }),
      });

      const data = await readApiResponse(response);

      setMessages((previous) => [
        ...previous,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: data.answer || "No answer was returned.",

          // Document citations are kept separate from web sources.
          citations: Array.isArray(data.citations)
            ? data.citations
            : [],

          // Assignment 7: external web sources.
          webSources: Array.isArray(data.web_sources)
            ? data.web_sources
            : [],

          // Agent routing decision.
          route: data.route || null,
          routeReason: data.route_reason || "",

          refused: data.refused || false,

          retrievedChunks: Array.isArray(
            data.retrieved_chunks_details
          )
            ? data.retrieved_chunks_details
            : [],

          retrievedCount: Number.isFinite(data.retrieved_chunks)
            ? data.retrieved_chunks
            : Array.isArray(data.retrieved_chunks_details)
              ? data.retrieved_chunks_details.length
              : 0,
        },
      ]);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: `I couldn't process your request. ${error.message}`,
          citations: [],
          webSources: [],
          retrievedChunks: [],
          error: true,
        },
      ]);
    } finally {
      setAsking(false);
    }
  }

  // ========================================
  // CHAT ACTIONS
  // ========================================

  function startNewChat() {
    if (asking) return;

    setMessages([]);
    setQuestion("");
  }

  function navigateTo(page) {
    setActivePage(page);
  }

  // ========================================
  // HEADER
  // ========================================

  function renderHeader() {
    const pageDetails = {
      overview: { title: "Overview" },
      assistant: { title: "AI Assistant" },
      documents: { title: "Document Library" },
    };

    const current = pageDetails[activePage];

    return (
      <header className="topbar">
        <div className="breadcrumb">
          <span>Acme Corp</span>
          <span className="breadcrumb-separator">/</span>
          <strong>{current.title}</strong>
        </div>

        <div className="topbar-actions">
          <div className="workspace-status">
            <span className="status-dot" />
            AI Workspace
          </div>

          <div className="avatar" title="Workspace user">
            A
          </div>
        </div>
      </header>
    );
  }

  // ========================================
  // OVERVIEW PAGE
  // ========================================

  function renderOverview() {
    return (
      <>
        <section className="welcome-section">
          <div>
            <span className="eyebrow">
              YOUR KNOWLEDGE WORKSPACE
            </span>

            <h1>Good to see you.</h1>

            <p>
              Everything your team needs to access company knowledge,
              in one intelligent workspace.
            </p>
          </div>

          <div className="welcome-art">
            <div className="welcome-art-circle circle-one" />
            <div className="welcome-art-circle circle-two" />
            <div className="welcome-art-icon">✧</div>
          </div>
        </section>

        <section className="stats-grid">
          <div className="stat-card">
            <div className="stat-top">
              <span className="stat-icon purple-icon">▤</span>
              <span className="stat-caption">DOCUMENTS</span>
            </div>

            <div className="stat-number">
              {documentsLoading ? "..." : documents.length}
            </div>

            <div className="stat-description">
              Indexed in your knowledge base
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-top">
              <span className="stat-icon blue-icon">✧</span>
              <span className="stat-caption">AI ACTIVITY</span>
            </div>

            <div className="stat-number">
              {
                messages.filter(
                  (message) => message.role === "user"
                ).length
              }
            </div>

            <div className="stat-description">
              Questions in current conversation
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-top">
              <span className="stat-icon green-icon">✓</span>
              <span className="stat-caption">WORKSPACE</span>
            </div>

            <div className="stat-number">Active</div>

            <div className="stat-description">
              Ready to retrieve company knowledge
            </div>
          </div>
        </section>

        <div className="overview-grid">
          <section className="panel quick-access-panel">
            <div className="section-heading">
              <div>
                <span className="eyebrow">GET STARTED</span>
                <h2>Quick access</h2>
              </div>
            </div>

            <button
              className="quick-action"
              onClick={() => navigateTo("assistant")}
              type="button"
            >
              <div className="quick-action-icon assistant-action-icon">
                ✧
              </div>

              <div className="quick-action-content">
                <strong>Ask your AI assistant</strong>
                <span>
                  Get answers from your company documents.
                </span>
              </div>

              <span className="quick-action-arrow">→</span>
            </button>

            <button
              className="quick-action"
              onClick={() => navigateTo("documents")}
              type="button"
            >
              <div className="quick-action-icon document-action-icon">
                ↑
              </div>

              <div className="quick-action-content">
                <strong>Upload company documents</strong>
                <span>
                  Add PDF and DOCX files to your knowledge base.
                </span>
              </div>

              <span className="quick-action-arrow">→</span>
            </button>
          </section>

          <section className="panel recent-panel">
            <div className="section-heading">
              <div>
                <span className="eyebrow">RECENT ACTIVITY</span>
                <h2>Recent documents</h2>
              </div>

              <button
                className="text-button"
                onClick={() => navigateTo("documents")}
                type="button"
              >
                View all →
              </button>
            </div>

            {documentsLoading ? (
              <div className="empty-state">
                <strong>Loading documents...</strong>
              </div>
            ) : documentsError ? (
              <div className="empty-state">
                <strong>Unable to load documents</strong>
                <p>{documentsError}</p>
              </div>
            ) : documents.length === 0 ? (
              <div className="empty-state">
                <div className="empty-state-icon">▤</div>
                <strong>No indexed documents</strong>
                <p>
                  Upload a PDF or DOCX file to build your knowledge base.
                </p>
              </div>
            ) : (
              <div className="document-list">
                {documents.slice(0, 4).map((document) => (
                  <DocumentItem
                    key={document.id}
                    document={document}
                  />
                ))}
              </div>
            )}
          </section>
        </div>

        <section className="bottom-banner">
          <div className="banner-icon">✧</div>

          <div>
            <strong>
              Your company knowledge, made accessible.
            </strong>

            <p>
              Search your enterprise documents with AI-powered retrieval
              and source citations.
            </p>
          </div>

          <button
            className="button button-primary"
            onClick={() => navigateTo("assistant")}
            type="button"
          >
            Open AI Assistant →
          </button>
        </section>
      </>
    );
  }

  // ========================================
  // AI ASSISTANT PAGE
  // ========================================

  function renderAssistant() {
    return (
      <section className="assistant-workspace">
        <div className="assistant-heading">
          <div>
            <span className="eyebrow">
              ACME CORP KNOWLEDGE ASSISTANT
            </span>

            <h1>How can I help you today?</h1>

            <p>
              Ask about company knowledge or public information.
              The agent decides whether to use your documents or web search.
            </p>
          </div>

          <button
            className="button button-secondary new-chat-button"
            onClick={startNewChat}
            disabled={asking}
            type="button"
          >
            + New conversation
          </button>
        </div>

        <div className="assistant-content-layout">
          <div className="chat-container">
            <div className="chat-toolbar">
              <div className="chat-toolbar-title">
                <div className="assistant-avatar">✧</div>

                <div>
                  <strong>Acme AI Assistant</strong>

                  <span>
                    <span className="status-dot" />
                    Ready to help
                  </span>
                </div>
              </div>

              <span className="secure-label">
                Document and web-grounded answers
              </span>
            </div>

            <div className="document-selector">
              <div className="document-selector-label">
                <span className="selector-icon">▤</span>

                <label htmlFor="document-selector">
                  Search in
                </label>
              </div>

              <select
                id="document-selector"
                value={selectedDocumentId}
                onChange={(event) =>
                  setSelectedDocumentId(event.target.value)
                }
                disabled={documentsLoading || asking}
              >
                <option value="">All Documents</option>

                {documents.map((document) => (
                  <option key={document.id} value={document.id}>
                    {document.filename}
                  </option>
                ))}
              </select>

              <span className="document-selector-count">
                {documentsLoading
                  ? "Loading..."
                  : `${documents.length} indexed`}
              </span>
            </div>

            {documentsError && (
              <div className="document-loading-error" role="alert">
                {documentsError}

                <button
                  type="button"
                  className="text-button"
                  onClick={fetchDocuments}
                >
                  Retry
                </button>
              </div>
            )}

            <div className="chat-messages">
              {messages.length === 0 && (
                <div className="chat-empty-state">
                  <div className="chat-welcome-icon">✧</div>

                  <h2>Welcome to Acme AI</h2>

                  <p>
                    I can answer questions using uploaded documents
                    or public web information when needed.
                  </p>

                  <div className="suggestion-list">
                    <button
                      type="button"
                      onClick={() =>
                        setQuestion(
                          "What are the standard working hours at Acme Corp?"
                        )
                      }
                    >
                      <span>◷</span>
                      What are the standard working hours?
                      <span className="suggestion-arrow">↗</span>
                    </button>

                    <button
                      type="button"
                      onClick={() =>
                        setQuestion(
                          "What should I do if I need IT support?"
                        )
                      }
                    >
                      <span>⌘</span>
                      How can I get IT support?
                      <span className="suggestion-arrow">↗</span>
                    </button>

                    <button
                      type="button"
                      onClick={() =>
                        setQuestion(
                          "What are the latest features in FastAPI?"
                        )
                      }
                    >
                      <span>◎</span>
                      What are the latest FastAPI features?
                      <span className="suggestion-arrow">↗</span>
                    </button>
                  </div>
                </div>
              )}

              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`message-row ${
                    message.role === "user"
                      ? "user-row"
                      : "assistant-row"
                  }`}
                >
                  {message.role === "assistant" && (
                    <div className="message-avatar">✧</div>
                  )}

                  <div className="message-content">
                    <div className="message-author">
                      {message.role === "user"
                        ? "You"
                        : "Acme AI Assistant"}
                    </div>

                    <div
                      className={`message-bubble ${
                        message.role === "user"
                          ? "user-bubble"
                          : "assistant-bubble"
                      } ${message.error ? "error-bubble" : ""}`}
                    >
                      {message.role === "assistant" && (
                        <RouteBadge route={message.route} />
                      )}

                      <ReactMarkdown>
                        {normalizeMarkdown(message.content)}
                      </ReactMarkdown>

                      {message.routeReason && (
                        <p className="route-reason">
                          <strong>Routing reason:</strong>{" "}
                          {message.routeReason}
                        </p>
                      )}

                      {/* Document citations */}
                      {message.citations?.length > 0 && (
                        <div className="citations">
                          <div className="citations-heading">
                            <span>▤</span>
                            Document citations
                          </div>

                          {groupCitations(message.citations).map(
                            (citation, index) => (
                              <div
                                className="citation-item"
                                key={`${citation.filename}-${index}`}
                              >
                                <span className="citation-file-icon">
                                  {getFileType(citation.filename)}
                                </span>

                                <div className="citation-information">
                                  <strong>{citation.filename}</strong>

                                  <span>
                                    {citation.pages.length > 0
                                      ? `Page${
                                          citation.pages.length > 1
                                            ? "s"
                                            : ""
                                        } ${citation.pages.join(", ")}`
                                      : "Page information unavailable"}
                                  </span>
                                </div>
                              </div>
                            )
                          )}
                        </div>
                      )}

                      {/* External web sources: never mixed with document citations */}
                      <WebSources sources={message.webSources} />
                    </div>
                  </div>

                  {message.role === "user" && (
                    <div className="user-message-avatar">A</div>
                  )}
                </div>
              ))}

              {asking && (
                <div className="message-row assistant-row">
                  <div className="message-avatar">✧</div>

                  <div className="message-content">
                    <div className="message-author">
                      Acme AI Assistant
                    </div>

                    <div className="message-bubble assistant-bubble typing-bubble">
                      <span />
                      <span />
                      <span />

                      <small>
                        Checking your documents and available sources...
                      </small>
                    </div>
                  </div>
                </div>
              )}

              <div ref={chatEndRef} />
            </div>

            <form className="chat-composer" onSubmit={handleAsk}>
              <div className="composer-input-wrapper">
                <textarea
                  id="question-input"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  onKeyDown={(event) => {
                    if (
                      event.key === "Enter" &&
                      !event.shiftKey &&
                      !event.nativeEvent.isComposing
                    ) {
                      event.preventDefault();
                      event.currentTarget.form.requestSubmit();
                    }
                  }}
                  placeholder="Ask about company documents or public information..."
                  rows={2}
                  disabled={asking}
                />

                <div className="composer-bottom">
                  <span>
                    The agent chooses the appropriate information source.
                  </span>

                  <button
                    type="submit"
                    className="send-button"
                    disabled={!question.trim() || asking}
                    aria-label="Send question"
                  >
                    {asking ? "..." : "↑"}
                  </button>
                </div>
              </div>
            </form>
          </div>

          {/* RIGHT: DOCUMENT RETRIEVAL DETAILS */}
          <aside className="retrieval-sidebar">
            <div className="retrieval-sidebar-header">
              <div>
                <span className="eyebrow">RAG PIPELINE</span>

                <h2>Retrieval details</h2>

                <p>
                  Document chunks retrieved for the latest AI response.
                  Web sources are displayed separately in the chat.
                </p>
              </div>

              <span className="retrieval-count">
                {latestRetrievedChunks.length}
              </span>
            </div>

            {asking ? (
              <div className="retrieval-placeholder">
                <div className="retrieval-placeholder-icon">⌕</div>

                <strong>Processing your question...</strong>

                <p>
                  Previous retrieval details remain visible until the
                  new answer is ready.
                </p>
              </div>
            ) : messages.length === 0 ? (
              <div className="retrieval-placeholder">
                <div className="retrieval-placeholder-icon">⌕</div>

                <strong>No retrieval yet</strong>

                <p>
                  Ask a question to see document chunks retrieved
                  by your RAG system.
                </p>
              </div>
            ) : (
              <RetrievedChunks
                chunks={latestRetrievedChunks}
                totalCount={
                  latestAssistantMessage?.retrievedCount ??
                  latestRetrievedChunks.length
                }
              />
            )}
          </aside>
        </div>

        <p className="assistant-disclaimer">
          AI-generated responses may need verification. Review the
          document citations and external web sources before relying
          on important information.
        </p>
      </section>
    );
  }

  // ========================================
  // DOCUMENT MANAGEMENT PAGE
  // ========================================

  function renderDocuments() {
    return (
      <>
        <section className="documents-intro">
          <div>
            <span className="eyebrow">COMPANY KNOWLEDGE</span>

            <h1>Document management</h1>

            <p>
              Upload and organize the documents used by your AI assistant.
            </p>
          </div>

          <div className="documents-count">
            <span className="documents-count-icon">▤</span>

            <div>
              <strong>
                {documentsLoading ? "..." : documents.length}
              </strong>

              <span>Indexed documents</span>
            </div>
          </div>
        </section>

        <div className="documents-layout">
          <div className="documents-main">
            <UploadPanel
              file={file}
              setFile={setFile}
              uploading={uploading}
              uploadMessage={uploadMessage}
              handleUpload={handleUpload}
            />

            <section className="panel all-documents-panel">
              <div className="section-heading">
                <div>
                  <span className="eyebrow">YOUR FILES</span>
                  <h2>Indexed documents</h2>
                </div>

                <span className="count-pill">
                  {documents.length} files
                </span>
              </div>

              {documentsLoading ? (
                <div className="empty-state document-empty">
                  <strong>Loading documents...</strong>
                </div>
              ) : documentsError ? (
                <div className="empty-state document-empty">
                  <strong>Unable to load documents</strong>

                  <p>{documentsError}</p>

                  <button
                    className="button button-secondary"
                    type="button"
                    onClick={fetchDocuments}
                  >
                    Try again
                  </button>
                </div>
              ) : documents.length === 0 ? (
                <div className="empty-state document-empty">
                  <div className="empty-state-icon">▤</div>

                  <strong>Your document library is empty</strong>

                  <p>
                    Upload your first PDF or DOCX file to begin building
                    your knowledge base.
                  </p>
                </div>
              ) : (
                <div className="document-list">
                  {documents.map((document) => (
                    <DocumentItem
                      key={document.id}
                      document={document}
                    />
                  ))}
                </div>
              )}
            </section>
          </div>

          <aside className="documents-sidebar">
            <section className="panel supported-panel">
              <span className="eyebrow">SUPPORTED FORMATS</span>

              <h3>File requirements</h3>

              <div className="format-item">
                <div className="format-icon pdf-icon">PDF</div>

                <div>
                  <strong>PDF documents</strong>
                  <span>Portable Document Format</span>
                </div>

                <span className="format-check">✓</span>
              </div>

              <div className="format-item">
                <div className="format-icon docx-icon">DOC</div>

                <div>
                  <strong>Word documents</strong>
                  <span>Microsoft DOCX format</span>
                </div>

                <span className="format-check">✓</span>
              </div>
            </section>

            <section className="knowledge-tip">
              <div className="tip-icon">✧</div>

              <strong>How document processing works</strong>

              <p>
                Uploaded documents are extracted, divided into smaller
                text chunks, converted into embeddings, and indexed for
                semantic search.
              </p>
            </section>
          </aside>
        </div>
      </>
    );
  }

  // ========================================
  // MAIN APPLICATION LAYOUT
  // ========================================

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">A</div>

          <div className="brand-text">
            <strong>
              acme<span>.</span>
            </strong>

            <small>INTELLIGENCE WORKSPACE</small>
          </div>
        </div>

        <div className="sidebar-workspace">
          <div className="workspace-avatar">AC</div>

          <div>
            <strong>Acme Corporation</strong>
            <span>Enterprise workspace</span>
          </div>

          <span className="workspace-menu">⌄</span>
        </div>

        <div className="sidebar-section-label">
          WORKSPACE
        </div>

        <nav className="sidebar-navigation">
          <NavigationItem
            icon="▦"
            label="Overview"
            active={activePage === "overview"}
            onClick={() => navigateTo("overview")}
          />

          <NavigationItem
            icon="✧"
            label="AI Assistant"
            active={activePage === "assistant"}
            onClick={() => navigateTo("assistant")}
          />

          <NavigationItem
            icon="▤"
            label="Documents"
            active={activePage === "documents"}
            onClick={() => navigateTo("documents")}
          />
        </nav>

        <div className="sidebar-section-label knowledge-label">
          KNOWLEDGE AREAS
        </div>

        <div className="knowledge-navigation">
          <div className="knowledge-link">
            <span className="knowledge-dot hr-dot" />
            Human Resources
          </div>

          <div className="knowledge-link">
            <span className="knowledge-dot it-dot" />
            IT & Helpdesk
          </div>

          <div className="knowledge-link">
            <span className="knowledge-dot security-dot" />
            Cybersecurity
          </div>

          <div className="knowledge-link">
            <span className="knowledge-dot operations-dot" />
            Operations
          </div>

          <div className="knowledge-link">
            <span className="knowledge-dot finance-dot" />
            Finance
          </div>
        </div>

        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <div className="help-icon">?</div>

            <div>
              <strong>Need help?</strong>
              <span>Enterprise knowledge workspace</span>
            </div>
          </div>

          <div className="sidebar-footer">
            <span className="sidebar-footer-dot" />
            Connected to local API
          </div>

          <div className="sidebar-version">
            Acme Corp Knowledge Assistant
          </div>
        </div>
      </aside>

      <main className="main-content">
        {renderHeader()}

        <div className="page-content">
          {activePage === "overview" && renderOverview()}
          {activePage === "assistant" && renderAssistant()}
          {activePage === "documents" && renderDocuments()}
        </div>
      </main>
    </div>
  );
}
