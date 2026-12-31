import { useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { AUTH_FLOWS, type ActorId, type AuthFlow, type Screen } from "../data/authFlows";

const STEP_DURATION_MS = 4000; // auto-play speed

const ACTOR_INFO: Record<ActorId, { icon: string; name: string; subtitle: string }> = {
  browser: { icon: "🖥️", name: "Browser", subtitle: "React · localhost:5173" },
  backend: { icon: "⚙️", name: "Backend", subtitle: "FastAPI · localhost:8000" },
  mongodb: { icon: "🍃", name: "MongoDB", subtitle: "authentication_db" },
  google: { icon: "🟦", name: "Google", subtitle: "accounts.google.com" },
};

const DB_TABLES = ["users", "sessions", "refresh_tokens", "google_login_requests"];

// What the browser / cookies / memory look like after a given step
function getSnapshot(flow: AuthFlow, stepIndex: number) {
  let screen: Screen = flow.startScreen;
  let cookies = flow.startCookies;
  let memory = flow.startMemory;
  for (let i = 0; i <= stepIndex; i++) {
    const step = flow.steps[i];
    if (step.screen) screen = step.screen;
    if (step.cookies) cookies = step.cookies;
    if (step.memory !== undefined) memory = step.memory;
  }
  return { screen, cookies, memory };
}

// Centre of an actor column in % (used to move the packet)
function actorCenter(flow: AuthFlow, actor: ActorId) {
  const index = flow.actors.indexOf(actor);
  return ((index + 0.5) / flow.actors.length) * 100;
}

// Tiny fake version of our app inside the Browser column
function MockScreen({ screen }: { screen: Screen }) {
  if (screen === "loading") {
    return (
      <div className="mock-screen mock-center">
        <div className="mock-spinner" />
        <p>Waiting for the server…</p>
      </div>
    );
  }
  if (screen === "dashboard") {
    return (
      <div className="mock-screen">
        <p className="mock-url">localhost:5173/dashboard</p>
        <h4>Welcome, Demo User 👋</h4>
        <div className="mock-row"><span>Email</span><span>demo@example.com</span></div>
        <div className="mock-row"><span>Status</span><span className="mock-ok">logged in ✔</span></div>
      </div>
    );
  }
  if (screen === "google") {
    return (
      <div className="mock-screen mock-google">
        <p className="mock-url">accounts.google.com</p>
        <h4><b>G</b> Sign in with Google</h4>
        <div className="mock-input">demo@gmail.com</div>
        <div className="mock-button mock-button-google">Next</div>
      </div>
    );
  }
  if (screen === "logged-out") {
    return (
      <div className="mock-screen mock-center">
        <p className="mock-url">localhost:5173/login</p>
        <h4>👋 Logged out</h4>
        <p>All sessions revoked</p>
      </div>
    );
  }

  // login / typing / clicked
  const isFilled = screen === "typing" || screen === "clicked";
  return (
    <div className="mock-screen">
      <p className="mock-url">localhost:5173/login</p>
      <h4>Login</h4>
      <div className="mock-input">
        {isFilled ? <span className={screen === "typing" ? "mock-typing" : ""}>demo@example.com</span> : <span className="mock-placeholder">Email</span>}
      </div>
      <div className="mock-input">
        {isFilled ? <span className={screen === "typing" ? "mock-typing mock-typing-late" : ""}>••••••••</span> : <span className="mock-placeholder">Password</span>}
      </div>
      <div className={screen === "clicked" ? "mock-button mock-button-clicked" : "mock-button"}>Login</div>
    </div>
  );
}

// Animated "How it works": actors, a moving packet, and the step explanation
function HowItWorksPage() {
  const { user } = useAuth();
  const [flowId, setFlowId] = useState(AUTH_FLOWS[0].id);
  const [stepIndex, setStepIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  const flow = AUTH_FLOWS.find((item) => item.id === flowId) ?? AUTH_FLOWS[0];
  const step = flow.steps[stepIndex];
  const isLastStep = stepIndex === flow.steps.length - 1;
  const snapshot = getSnapshot(flow, stepIndex);
  const previousCookies = stepIndex > 0 ? getSnapshot(flow, stepIndex - 1).cookies : flow.startCookies;

  // Auto-play: go to the next step every few seconds, stop at the end
  useEffect(() => {
    if (!isPlaying) return;
    if (isLastStep) {
      setIsPlaying(false);
      return;
    }
    const timer = setTimeout(() => setStepIndex((index) => index + 1), STEP_DURATION_MS);
    return () => clearTimeout(timer);
  }, [isPlaying, isLastStep, stepIndex]);

  function chooseFlow(newFlowId: string) {
    setFlowId(newFlowId);
    setStepIndex(0);
    setIsPlaying(false);
  }

  function handlePlayClick() {
    if (isLastStep) setStepIndex(0); // replay from the start
    setIsPlaying(!isPlaying || isLastStep);
  }

  // Packet position (from -> to). Same actor = an action inside that actor.
  const fromPercent = actorCenter(flow, step.from);
  const toPercent = actorCenter(flow, step.to);
  const isSelfAction = step.from === step.to;
  const goesRight = toPercent > fromPercent;
  const packetStyle = { "--from": `${fromPercent}%`, "--to": `${toPercent}%` } as CSSProperties;
  const trailStyle: CSSProperties = {
    left: `${Math.min(fromPercent, toPercent)}%`,
    width: `${Math.abs(toPercent - fromPercent)}%`,
    transformOrigin: goesRight ? "left" : "right",
  };

  return (
    <div className="hiw-page">
      <header className="hiw-header">
        <div>
          <Link to={user ? "/dashboard" : "/login"} className="db-back-link">
            ← Back to {user ? "dashboard" : "login"}
          </Link>
          <h1>▶ How authentication works</h1>
          <p className="db-muted">Watch every request, cookie and database write of this app, step by step.</p>
        </div>
      </header>

      <div className="hiw-flow-tabs">
        {AUTH_FLOWS.map((item) => (
          <button key={item.id} className={item.id === flow.id ? "hiw-flow-tab hiw-flow-tab-active" : "hiw-flow-tab"} onClick={() => chooseFlow(item.id)}>
            {item.emoji} {item.name}
          </button>
        ))}
      </div>
      <p className="hiw-summary">{flow.summary}</p>

      <div className="hiw-stage">
        {/* Row 1: actors */}
        <div className="hiw-actors" style={{ gridTemplateColumns: `repeat(${flow.actors.length}, 1fr)` }}>
          {flow.actors.map((actor) => {
            const isActive = actor === step.from || actor === step.to;
            return (
              <div key={actor} className={`hiw-actor hiw-actor-${actor} ${isActive ? "hiw-actor-active" : ""}`}>
                <span className="hiw-actor-icon">{ACTOR_INFO[actor].icon}</span>
                <div>
                  <b>{ACTOR_INFO[actor].name}</b>
                  <small>{ACTOR_INFO[actor].subtitle}</small>
                </div>
              </div>
            );
          })}
        </div>

        {/* Row 2: the network wire with the moving packet */}
        <div className="hiw-wire">
          <div className="hiw-wire-line" />
          {flow.actors.map((actor) => (
            <span key={actor} className="hiw-wire-dot" style={{ left: `${actorCenter(flow, actor)}%` }} />
          ))}
          {!isSelfAction && <div key={`trail-${flow.id}-${stepIndex}`} className="hiw-trail" style={trailStyle} />}
          <div
            key={`packet-${flow.id}-${stepIndex}`}
            className={isSelfAction ? "hiw-packet hiw-packet-self" : `hiw-packet hiw-packet-${step.from}`}
            style={packetStyle}
          >
            {isSelfAction ? "⚙ " : !goesRight ? "← " : ""}
            {step.label}
            {!isSelfAction && goesRight ? " →" : ""}
          </div>
        </div>

        {/* Row 3: what is inside each actor right now */}
        <div className="hiw-bodies" style={{ gridTemplateColumns: `repeat(${flow.actors.length}, 1fr)` }}>
          {flow.actors.map((actor) => (
            <div key={actor} className="hiw-body">
              {actor === "browser" && (
                <>
                  <MockScreen key={`${flow.id}-${snapshot.screen}`} screen={snapshot.screen} />
                  <p className="hiw-box-title">🍪 Cookie jar</p>
                  {snapshot.cookies.length === 0 ? (
                    <p className="hiw-empty">empty</p>
                  ) : (
                    snapshot.cookies.map((cookie) => (
                      <div key={cookie} className={previousCookies.includes(cookie) ? "hiw-cookie" : "hiw-cookie hiw-new"}>{cookie}</div>
                    ))
                  )}
                  <p className="hiw-box-title">🧠 React memory</p>
                  <div className={snapshot.memory ? "hiw-memory" : "hiw-empty"}>{snapshot.memory ?? "no access token"}</div>
                </>
              )}

              {actor === "backend" && (
                <div className={step.from === "backend" || step.to === "backend" ? "hiw-code hiw-code-active" : "hiw-code"}>
                  <p className="hiw-box-title">📄 Running now</p>
                  {step.code && (step.from === "backend" || step.to === "backend")
                    ? <code key={`${flow.id}-${stepIndex}`} className="hiw-new">{step.code}</code>
                    : <span className="hiw-empty">waiting for a request…</span>}
                  {step.code && step.from !== "backend" && step.to !== "backend" && (
                    <>
                      <p className="hiw-box-title">📄 Frontend code</p>
                      <code>{step.code}</code>
                    </>
                  )}
                </div>
              )}

              {actor === "mongodb" && (
                <div className="hiw-tables">
                  <p className="hiw-box-title">🗂 Collections</p>
                  {DB_TABLES.map((table) => (
                    <div key={table} className={step.table === table ? "hiw-table hiw-table-active" : "hiw-table"}>
                      {table}
                    </div>
                  ))}
                </div>
              )}

              {actor === "google" && (
                <div className="hiw-google">
                  <p className="hiw-box-title">🔑 Google OAuth server</p>
                  <p>Checks the user's Google password, the PKCE code_verifier and the client_secret, then signs an ID token.</p>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Step explanation + controls */}
      <div className="hiw-step-card">
        <div className="hiw-step-head">
          <span className="hiw-step-number">Step {stepIndex + 1} / {flow.steps.length}</span>
          <h2 key={`${flow.id}-${stepIndex}`} className="hiw-new">{step.title}</h2>
        </div>
        <ul>
          {step.details.map((detail) => (
            <li key={detail}>{detail}</li>
          ))}
        </ul>

        <div className="hiw-controls">
          <button onClick={() => { setIsPlaying(false); setStepIndex(0); }} title="Restart">⏮</button>
          <button onClick={() => { setIsPlaying(false); setStepIndex(stepIndex - 1); }} disabled={stepIndex === 0}>◀ Prev</button>
          <button className="hiw-play" onClick={handlePlayClick}>
            {isPlaying ? "⏸ Pause" : isLastStep ? "↻ Replay" : "▶ Play"}
          </button>
          <button onClick={() => { setIsPlaying(false); setStepIndex(stepIndex + 1); }} disabled={isLastStep}>Next ▶</button>
        </div>

        <div className="hiw-dots">
          {flow.steps.map((item, index) => (
            <button
              key={index}
              className={index === stepIndex ? "hiw-dot hiw-dot-active" : index < stepIndex ? "hiw-dot hiw-dot-done" : "hiw-dot"}
              onClick={() => { setIsPlaying(false); setStepIndex(index); }}
              title={item.title}
            />
          ))}
        </div>
      </div>
    </div>
  );
}

export default HowItWorksPage;
