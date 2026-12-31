import {
  useEffect,
  useRef,
  useState,
} from "react";

import {
  BrainCircuit,
  Plus,
  MessageSquare,
  ShieldCheck,
  ArrowUp,
  Menu,
  FileText,
  CalendarDays,
  Wallet,
  Clock,
  Lock,
  Square,
  X,
} from "lucide-react";

import {
  checkHealth,
  askQuestion,
} from "./services/api";

import "./App.css";
import "./styles/workspace.css";

import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  NavLink,
  useLocation,
  useNavigate,
} from "react-router-dom";

import {
  Library,
  History,
  ChartColumn,
} from "lucide-react";

import DocumentLibrary from "./pages/DocumentLibrary";
import PolicyVersions from "./pages/PolicyVersions";
import Evaluation from "./pages/Evaluation";

const links = [
  ["/", "Knowledge Assistant", BrainCircuit],
  ["/documents", "Document Library", Library],
  ["/versions", "Policy Versions", History],
  ["/evaluation", "Evaluation Dashboard", ChartColumn],
];


// =========================================================
// SUGGESTED QUESTIONS
// =========================================================

const examples = [
  [
    CalendarDays,
    "Leave",
    "How many earned leave days do I get per year?",
  ],

  [
    Wallet,
    "Expenses",
    "How did the expense claim deadline change in 2026?",
  ],

  [
    Clock,
    "Work hours",
    "What were the core collaboration hours in 2025?",
  ],

  [
    Lock,
    "IT security",
    "When does contractor system access expire?",
  ],
];


// =========================================================
// ASSISTANT ANSWER AND CITATIONS
// =========================================================

function Answer({ turn }) {
  const box = useRef(null);

  const sources = Array.isArray(turn.sources)
    ? turn.sources.filter(Boolean)
    : [];

  const label = (source, index) =>
    source.citation_id ||
    source.source_id ||
    `S${index + 1}`;

  const today = new Date().toLocaleDateString(
    "sv-SE",
    {
      timeZone: "Asia/Kolkata",
    }
  );

  function reveal(index) {
    const card =
      box.current.querySelectorAll("details")[index];

    card.open = true;

    card.querySelector("summary").focus();

    card.scrollIntoView({
      block: "nearest",
    });
  }

  return (
    <div ref={box} className="answer">
      <strong>
        <BrainCircuit size={20} />
        KnowFlow AI
      </strong>

      {turn.answer_method === "policy_excerpt" && (
        <small>Policy excerpts only</small>
      )}

      {/* Clickable citations */}

      <div className="copy">
        {turn.answer
          .split(/(\[S\d+\])/g)
          .map((part, key) => {
            const index = sources.findIndex(
              (source, sourceIndex) =>
                part ===
                `[${label(source, sourceIndex)}]`
            );

            if (index < 0) {
              return part;
            }

            return (
              <button
                key={key}
                className="cite"
                onClick={() => reveal(index)}
              >
                {part}
              </button>
            );
          })}
      </div>

      {/* Expandable policy evidence */}

      {sources.map((source, index) => {
        const from = source.valid_from;

        const to = source.valid_to;

        const status =
          to && to < today
            ? "Historical"
            : from && from > today
              ? "Upcoming"
              : from
                ? "Current"
                : "";

        return (
          <details key={index}>
            <summary>
              <FileText size={15} />

              {" "}

              {label(source, index)}

              {" · "}

              {source.section_title ||
                source.policy_id ||
                "Policy"}

              {status && (
                <span className={status}>
                  {status}
                </span>
              )}
            </summary>

            <small>
              {[
                source.record_id,

                source.page_number != null &&
                  `Page ${source.page_number}`,

                source.source_file,
              ]
                .filter(Boolean)
                .join(" · ")}
            </small>

            {from && (
              <small>
                Valid from {from}

                {to && ` through ${to}`}
              </small>
            )}

            <div className="copy">
              {source.text ||
                "No preview available."}
            </div>
          </details>
        );
      })}
    </div>
  );
}


// =========================================================
// NEW CONVERSATION
// =========================================================

const blank = (id) => ({
  id,
  draft: "",
  turns: [],
});


// =========================================================
// MAIN APPLICATION
// =========================================================

export default function App() {
  return (
    <BrowserRouter>
      <Workspace />
    </BrowserRouter>
  );
}

function Workspace() {

  const { pathname } = useLocation();

  const navigate = useNavigate();

  const isChat = pathname === "/";

  const title =
    links.find(
      ([path]) => path === pathname
    )?.[1] || "KnowFlow AI";
  const [chats, setChats] = useState([
    blank(0),
  ]);

  const [active, setActive] = useState(0);

  const [menu, setMenu] = useState(false);

  const [health, setHealth] =
    useState("Checking");

  const [busy, setBusy] = useState(null);

  const seq = useRef(0);

  const request = useRef(null);

  const input = useRef(null);

  const last = useRef(null);

  const chat = chats.find(
    (item) => item.id === active
  );


  // =======================================================
  // CONNECTION MONITORING
  // =======================================================

  useEffect(() => {
    let alive = true;

    async function ping() {
      try {
        await checkHealth();

        if (alive) {
          setHealth("Connected");
        }
      } catch {
        if (alive) {
          setHealth("Unavailable");
        }
      }
    }

    ping();

    const timer = setInterval(
      ping,
      30000
    );

    return () => {
      alive = false;

      clearInterval(timer);

      request.current?.abort();
    };
  }, []);


  // =======================================================
  // SCROLL TO LATEST CONVERSATION TURN
  // =======================================================

  useEffect(() => {
    if (isChat) last.current?.scrollIntoView({
      block: "start",
    });
  }, [active, chat.turns, isChat]);


  // =======================================================
  // CONVERSATION MANAGEMENT
  // =======================================================

  function update(id, fn) {
    setChats((old) =>
      old.map((item) =>
        item.id === id ? fn(item) : item
      )
    );
  }

  function edit(draft) {
    update(active, (item) => ({
      ...item,
      draft,
    }));
  }

  function select(id) {
    setActive(id);

    if (!isChat) {
      navigate("/");
    }

    setMenu(false);
  }

  function create() {
    const empty = chats.find(
      (item) =>
        !item.turns.length &&
        !item.draft
    );

    if (empty) {
      return select(empty.id);
    }

    const id = ++seq.current;

    setChats((old) => [
      blank(id),
      ...old,
    ]);

    select(id);
  }


  // =======================================================
  // SEND QUESTION
  // =======================================================

  async function send(text, retry = false) {
    const question = text.trim();

    if (!question || request.current) {
      return;
    }

    const controller = new AbortController();

    request.current = controller;

    setBusy(active);

    const id = ++seq.current;

    update(active, (item) => ({
      ...item,

      draft: retry ? item.draft : "",

      turns: [
        ...(retry
          ? item.turns.slice(0, -1)
          : item.turns),

        {
          id,
          question,
        },
      ],
    }));

    let reply;

    try {
      const data = await askQuestion(
        question,
        controller.signal
      );

      reply = {
        answer: data.answer,

        sources: data.sources,

        answer_method: data.answer_method,
      };
    } catch (error) {
      reply = {
        error: error.message,
      };
    } finally {
      request.current = null;

      setBusy(null);
    }

    update(active, (item) => ({
      ...item,

      turns: item.turns.map((turn) =>
        turn.id === id
          ? {
              ...turn,
              ...reply,
            }
          : turn
      ),
    }));
  }


  // =======================================================
  // APPLICATION UI
  // =======================================================

  return (
    <div className="kf">

      {/* SIDEBAR */}

      <aside className={menu ? "open" : ""}>
        <strong className="brand">
          <BrainCircuit />
          KnowFlow AI
        </strong>

        <button
          className="new"
          onClick={create}
        >
          <Plus size={18} />

          New conversation
        </button>

        <nav
          className="sections"
          aria-label="Workspace"
        >
          {links.map(([path, label, Icon]) => (
            <NavLink
              key={path}
              to={path}
              end
              onClick={() => setMenu(false)}
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        <small>THIS SESSION</small>

        <nav className="history" aria-label="Session conversations">
          {chats.map((item) => (
            <button
              key={item.id}
              aria-current={isChat && active === item.id}
              onClick={() => select(item.id)}
            >
              <MessageSquare size={16} />

              <span>
                {item.turns[0]?.question ||
                  "New conversation"}
              </span>

              {busy === item.id && "…"}
            </button>
          ))}
        </nav>

        <small>
          <ShieldCheck size={16} />

          Employee workspace
        </small>
      </aside>


      {/* MAIN CONTENT */}

      <main>

        {/* HEADER */}

        <header>
          <button
            className="mobile"
            aria-label="Toggle navigation"
            aria-expanded={menu}
            onClick={() => setMenu(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>

          <b>{title}</b>

          <small className={health}>
            {health}
          </small>
        </header>


        {/* CONVERSATION */}

        <section
          hidden={!isChat} className="feed"
          onClick={() => setMenu(false)}
        >
          <div className="wrap">

            {/* WELCOME SCREEN */}

            {!chat.turns.length && (
              <div className="welcome">
                <BrainCircuit size={38} />

                <h1>
                  What would you like to know?
                </h1>

                <p>
                  Find a policy, check a deadline or
                  compare past and current rules.
                </p>

                <div className="grid">
                  {examples.map(
                    ([Icon, title, question]) => (
                      <button
                        key={title}
                        onClick={() => {
                          edit(question);

                          input.current.focus();
                        }}
                      >
                        <strong>
                          <Icon size={18} />

                          {title}
                        </strong>

                        {question}
                      </button>
                    )
                  )}
                </div>
              </div>
            )}


            {/* CHAT MESSAGES */}

            {chat.turns.map((turn, index) => (
              <article
                key={turn.id}
                ref={
                  index === chat.turns.length - 1
                    ? last
                    : null
                }
              >
                <div className="question copy">
                  {turn.question}
                </div>

                <div aria-live="polite">
                  {turn.error ? (
                    <div className="error">
                      {turn.error}

                      {index ===
                        chat.turns.length - 1 && (
                        <button
                          disabled={busy !== null}
                          onClick={() =>
                            send(
                              turn.question,
                              true
                            )
                          }
                        >
                          Retry
                        </button>
                      )}
                    </div>
                  ) : turn.answer ? (
                    <Answer turn={turn} />
                  ) : (
                    <small className="loading">
                      Checking policies…
                    </small>
                  )}
                </div>
              </article>
            ))}
          </div>
        </section>


        {/* QUESTION INPUT */}

        <footer hidden={!isChat}>
          <form
            className="wrap"
            onSubmit={(event) => {
              event.preventDefault();

              send(chat.draft);
            }}
          >
            <textarea
              ref={input}
              rows={2}
              maxLength={2000}
              value={chat.draft}
              placeholder="Ask about company policies…"
              aria-label="Ask a policy question"
              onChange={(event) =>
                edit(event.target.value)
              }
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();

                  send(chat.draft);
                }
              }}
            />

            {busy === active ? (
              <button
                type="button"
                aria-label="Stop waiting"
                onClick={() =>
                  request.current?.abort()
                }
              >
                <Square size={16} />
              </button>
            ) : (
              <button
                type="submit"
                aria-label="Send"
                disabled={
                  busy !== null ||
                  !chat.draft.trim()
                }
              >
                <ArrowUp size={21} />
              </button>
            )}
          </form>

          <small>
            {busy !== null && busy !== active
              ? "Waiting for an answer in another chat."
              : "Ask each question in full. Chat history clears on refresh."}
          </small>
        </footer>
        <Routes>

          <Route
            path="/"
            element={null}
          />

          <Route
            path="/documents"
            element={<DocumentLibrary />}
          />

          <Route
            path="/versions"
            element={<PolicyVersions />}
          />

          <Route
            path="/evaluation"
            element={<Evaluation />}
          />

          <Route
            path="*"
            element={<Navigate to="/" replace />}
          />

        </Routes>

      </main>
    </div>
  );
}