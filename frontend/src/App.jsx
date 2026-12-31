
import { useState } from "react";
import "./App.css";

function App() {
  const [request, setRequest] = useState("");
  const [result, setResult] = useState(null);
  const [editedBrief, setEditedBrief] = useState("");
  const [checkedItems, setCheckedItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copyMessage, setCopyMessage] = useState("");

  const sampleRequest =
    "Build a modern website for my online clothing store quickly. It should have product pages and payment options. Make it mobile friendly. I need it ready as soon as possible.";

  // Supports both string and object responses from the backend.
  const getText = (item, field) => {
    if (typeof item === "string") return item;
    if (item && typeof item === "object") {
      return item[field] || item.text || item.question || "";
    }
    return "";
  };

  const getArray = (value) => (Array.isArray(value) ? value : []);

  async function analyseRequest() {
    if (!request.trim()) {
      setError("Please enter a project request.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);
    setCopyMessage("");
    setCheckedItems([]);

    try {
      const response = await fetch("https://briefready-api-7oby.onrender.com/api/analyze", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ request }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Analysis failed.");
      }

      setResult(data);
      setEditedBrief(data.draft_brief || "");
    } catch (err) {
      setError(
        "Unable to connect to BriefReady. Check that the backend is running. " +
          err.message
      );
    } finally {
      setLoading(false);
    }
  }

  function loadSample() {
    setRequest(sampleRequest);
    setResult(null);
    setError("");
    setCopyMessage("");
    setCheckedItems([]);
  }

  function toggleChecklist(index) {
    setCheckedItems((previous) =>
      previous.includes(index)
        ? previous.filter((item) => item !== index)
        : [...previous, index]
    );
  }

  async function copyText(text, label) {
    try {
      await navigator.clipboard.writeText(text);
      setCopyMessage(label + " copied successfully!");
    } catch {
      setCopyMessage(
        "Copy failed. Please select and copy the text manually."
      );
    }
  }

  const confirmed = getArray(result?.confirmed);
  const unclear = getArray(result?.unclear);
  const missing = getArray(result?.missing);
  const deliverables = getArray(result?.deliverables);
  const questions = getArray(result?.questions);
  const priorities = getArray(result?.question_priorities);

  return (
    <div className="app">
      <nav className="navbar">
        <a className="logo" href="#home">
          <span className="logo-icon">✦</span>
          BriefReady<span className="logo-dot">.</span>
        </a>

        <div className="nav-right">
          <span className="nav-tag">AI PROJECT BRIEF ASSISTANT</span>
          <span className="nav-status">
            <span className="status-dot"></span>
            AI Powered
          </span>
        </div>
      </nav>

      <main className="main-container" id="home">
        <section className="hero">
          <div className="hero-label">
            <span>✦</span> TURN VAGUE INTO CLEAR
          </div>

          <h1>
            Every great project
            <br />
            starts with a <span>clear brief.</span>
          </h1>

          <p className="hero-description">
            Paste a client's project request. Let BriefReady identify
            what's confirmed, what's unclear, and what's still missing.
            Turn confusing ideas into structured project briefs.
          </p>

          <div className="hero-features">
            <span>✓ Requirement analysis</span>
            <span>✓ Missing decisions</span>
            <span>✓ Editable project brief</span>
          </div>
        </section>

        <section className="input-card">
          <div className="section-heading">
            <div>
              <span className="eyebrow">START YOUR ANALYSIS</span>
              <h2>Project request</h2>
              <p>Paste the original message from your client below.</p>
            </div>

            <button className="sample-button" onClick={loadSample}>
              Try sample request <span>↗</span>
            </button>
          </div>

          <textarea
            className="request-textarea"
            value={request}
            onChange={(e) => {
              setRequest(e.target.value);
              setResult(null);
              setError("");
              setCopyMessage("");
            }}
            placeholder="Example: I need a website for my business. It should look modern and work on mobile..."
          />

          <div className="input-footer">
            <span>{request.length} characters</span>

            <button
              className="analyse-button"
              onClick={analyseRequest}
              disabled={!request.trim() || loading}
            >
              {loading ? (
                <>
                  <span className="button-spinner"></span>
                  Analysing...
                </>
              ) : (
                <>✦ Analyse request <span>→</span></>
              )}
            </button>
          </div>

          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
        </section>

        {!result && !loading && (
          <section className="empty-state">
            <div className="empty-icon">✧</div>
            <h3>Your project clarity starts here</h3>
            <p>
              Submit a client request to discover confirmed requirements,
              unclear wording, missing decisions, and the questions you
              should ask before starting the project.
            </p>
          </section>
        )}

        {loading && (
          <div className="loading-state">
            <div className="loader"></div>
            <h3>Understanding your project...</h3>
            <p>AI is reviewing the request and preparing your brief.</p>
          </div>
        )}

        {result && (
          <section className="result-section">
            <div className="result-heading">
              <div>
                <span className="result-label">
                  <span className="status-dot"></span>
                  ANALYSIS COMPLETE
                </span>
                <h2>Your project review</h2>
                <p>Review the findings before finalising your project brief.</p>
              </div>

              <span className="demo-badge">
                {result.analysis_mode === "AI" ? "✦ AI ANALYSIS" : "ANALYSIS"}
              </span>
            </div>

            <div className="original-card">
              <span className="eyebrow">CLIENT'S ORIGINAL WORDS</span>
              <h3>Original request</h3>
              <p>{result.original_request || request}</p>
            </div>

            <div className="result-grid">
              <div className="result-card confirmed">
                <div className="result-card-heading">
                  <span className="result-icon">✓</span>
                  <div>
                    <h3>Confirmed</h3>
                    <span className="count-label">
                      {confirmed.length} requirements
                    </span>
                  </div>
                </div>

                {confirmed.length > 0 ? (
                  confirmed.map((item, index) => (
                    <div className="analysis-item" key={index}>
                      <p>{getText(item, "text")}</p>

                      {typeof item === "object" &&
                        item?.evidence && (
                          <small>Evidence: "{item.evidence}"</small>
                        )}
                    </div>
                  ))
                ) : (
                  <p className="empty-result">
                    No confirmed requirements identified.
                  </p>
                )}
              </div>

              <div className="result-card unclear">
                <div className="result-card-heading">
                  <span className="result-icon">!</span>
                  <div>
                    <h3>Unclear</h3>
                    <span className="count-label">
                      {unclear.length} items to clarify
                    </span>
                  </div>
                </div>

                {unclear.length > 0 ? (
                  unclear.map((item, index) => (
                    <div className="analysis-item" key={index}>
                      <p>{getText(item, "text")}</p>

                      {typeof item === "object" && item?.reason && (
                        <small>{item.reason}</small>
                      )}

                      {typeof item === "object" && item?.evidence && (
                        <small>Evidence: "{item.evidence}"</small>
                      )}
                    </div>
                  ))
                ) : (
                  <p className="empty-result">
                    No unclear wording identified.
                  </p>
                )}
              </div>

              <div className="result-card missing">
                <div className="result-card-heading">
                  <span className="result-icon">?</span>
                  <div>
                    <h3>Missing decisions</h3>
                    <span className="count-label">
                      {missing.length} details needed
                    </span>
                  </div>
                </div>

                {missing.length > 0 ? (
                  missing.map((item, index) => (
                    <div className="analysis-item" key={index}>
                      <p>{getText(item, "text")}</p>

                      {typeof item === "object" && item?.reason && (
                        <small>{item.reason}</small>
                      )}
                    </div>
                  ))
                ) : (
                  <p className="empty-result">
                    No missing decisions identified.
                  </p>
                )}
              </div>
            </div>

            <div className="placeholder-card">
              <div className="card-title-row">
                <div>
                  <span className="eyebrow">PROJECT SCOPE</span>
                  <h3>Deliverables checklist</h3>
                </div>

                <span className="completion-count">
                  {checkedItems.length}/{deliverables.length} completed
                </span>
              </div>

              {deliverables.map((item, index) => (
                <label className="check-item" key={index}>
                  <input
                    type="checkbox"
                    checked={checkedItems.includes(index)}
                    onChange={() => toggleChecklist(index)}
                  />
                  <span>{getText(item, "text")}</span>
                </label>
              ))}

              {deliverables.length === 0 && (
                <p className="empty-result">
                  No deliverables could be extracted yet.
                </p>
              )}
            </div>

            <div className="placeholder-card">
              <div className="card-title-row">
                <div>
                  <span className="eyebrow">CLIENT CLARIFICATION</span>
                  <h3>Questions to ask your client</h3>
                </div>
                <span className="completion-count">
                  {questions.length} questions
                </span>
              </div>

              {questions.map((item, index) => {
                const priority =
                  typeof item === "string"
                    ? priorities[index] || "Medium"
                    : item.priority || "Medium";

                return (
                  <div className="question-item" key={index}>
                    <span
                      className={`priority-label ${String(
                        priority
                      ).toLowerCase()}`}
                    >
                      {priority}
                    </span>

                    <p>{getText(item, "question")}</p>
                  </div>
                );
              })}

              {questions.length === 0 && (
                <p className="empty-result">
                  No client questions generated.
                </p>
              )}
            </div>

            <div className="placeholder-card brief-editor">
              <div className="card-title-row">
                <div>
                  <span className="eyebrow">YOUR WORKING DOCUMENT</span>
                  <h3>Editable project brief</h3>
                  <p>
                    Review and edit the AI-generated draft before sharing it.
                  </p>
                </div>

                <button
                  className="copy-button"
                  onClick={() => copyText(editedBrief, "Project brief")}
                  disabled={!editedBrief}
                >
                  Copy brief
                </button>
              </div>

              <textarea
                className="brief-textarea"
                value={editedBrief}
                onChange={(e) => setEditedBrief(e.target.value)}
                placeholder="Your generated project brief will appear here..."
              />

              <button
                className="copy-button secondary-copy"
                onClick={() =>
                  copyText(
                    deliverables
                      .map((item) => "- " + getText(item, "text"))
                      .join("\n"),
                    "Deliverables"
                  )
                }
                disabled={deliverables.length === 0}
              >
                Copy deliverables
              </button>
            </div>

            {copyMessage && (
              <p className="success-message" role="status">
                ✓ {copyMessage}
              </p>
            )}
          </section>
        )}
      </main>

      <footer>
        <div className="footer-brand">
          <span className="logo-icon">✦</span>
          <strong>BriefReady</strong>
        </div>
        <span>Clarity before creativity.</span>
        <span className="footer-event">Built for CodePulse 48</span>
      </footer>
    </div>
  );
}

export default App;
