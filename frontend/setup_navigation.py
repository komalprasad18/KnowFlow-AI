from pathlib import Path
from datetime import datetime
import shutil


# =========================================================
# PROJECT PATHS
# =========================================================

src = Path("src")
app = src / "App.jsx"

if not app.exists():
    raise SystemExit(
        "Run this script from the frontend folder."
    )

text = app.read_text(encoding="utf-8-sig")

if "BrowserRouter" in text:
    raise SystemExit(
        "Routing is already installed. No changes made."
    )


# =========================================================
# SAFE CODE REPLACEMENT
# =========================================================

def replace(old, new):

    global text

    if text.count(old) != 1:

        raise SystemExit(
            "Unexpected App.jsx structure at:\n"
            + old
            + "\nNo changes made."
        )

    text = text.replace(old, new)


# =========================================================
# CREATE PAGE COMPONENTS
# =========================================================

pages = {

    "DocumentLibrary":
        "Browse the policy sections available to you.",

    "PolicyVersions":
        "Compare policy versions and effective dates.",

    "Evaluation":
        "Review retrieval quality and response times."
}

files = {}

for name, description in pages.items():

    files[src / "pages" / (name + ".jsx")] = f'''
export default function {name}() {{
  return (
    <section className="feed">
      <div className="wrap">
        <h1>{description}</h1>

        <p>This page is awaiting its data connection.</p>
      </div>
    </section>
  );
}}
'''


# =========================================================
# SHARED NAVIGATION STYLES
# =========================================================

files[src / "styles/workspace.css"] = """
.kf aside {
  flex-shrink: 0;
  min-height: 0;
  overflow-y: auto;
}

.kf aside > * {
  flex-shrink: 0;
}

.kf aside .sections {
  flex: none;
  display: grid;
  gap: 4px;
}

.kf .sections a {
  display: flex;
  align-items: center;
  gap: 10px;

  padding: 10px;

  border-radius: 10px;

  font-size: 14px;
  color: #bcc8dc;

  text-decoration: none;
}

.kf .sections a:hover {
  background: #202c41;
}

.kf .sections a[aria-current="page"] {
  color: #dedaff;
  background: #282946;
}

.kf .sections a:focus-visible {
  outline: 2px solid var(--accent);
}

.kf aside .history {
  flex: 1 0 72px;
}

.kf main [hidden] {
  display: none;
}

.kf main {
  min-height: 0;
}

@media (max-width: 760px) {

  .kf aside .history {
    flex: none;
  }

  .kf aside.open {
    max-height: calc(100dvh - 56px);
  }

  .kf header b {
    font-size: 14px;
    line-height: 1.2;
  }

  .kf header small {
    flex: none;
  }
}
"""


# =========================================================
# ADD REACT ROUTER IMPORTS
# =========================================================

replace(
    'import "./App.css";',

    '''import "./App.css";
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
];'''
)


# =========================================================
# CREATE SHARED WORKSPACE
# =========================================================

replace(
    "export default function App() {",

    '''export default function App() {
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
    )?.[1] || "KnowFlow AI";'''
)


# =========================================================
# PRESERVE CHAT NAVIGATION
# =========================================================

replace(
    "setActive(id);",

    '''setActive(id);

    if (!isChat) {
      navigate("/");
    }'''
)


# =========================================================
# PREVENT BACKGROUND CHAT SCROLLING
# =========================================================

replace(
    "last.current?.scrollIntoView",

    "if (isChat) last.current?.scrollIntoView"
)

replace(
    "[active, chat.turns]",

    "[active, chat.turns, isChat]"
)


# =========================================================
# ADD SIDEBAR NAVIGATION
# =========================================================

replace(
    "<small>THIS SESSION</small>",

    '''<nav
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

        <small>THIS SESSION</small>'''
)


# =========================================================
# CONVERSATION HISTORY
# =========================================================

replace(
    "<nav>",

    '<nav className="history" aria-label="Session conversations">'
)

replace(
    "aria-current={active === item.id}",

    "aria-current={isChat && active === item.id}"
)


# =========================================================
# DYNAMIC HEADER
# =========================================================

replace(
    "Toggle history",

    "Toggle navigation"
)

replace(
    "<b>Policy assistant</b>",

    "<b>{title}</b>"
)


# =========================================================
# PRESERVE CHAT STATE WHEN SWITCHING PAGES
# =========================================================

replace(
    'className="feed"',

    'hidden={!isChat} className="feed"'
)

replace(
    "<footer>",

    "<footer hidden={!isChat}>"
)


# =========================================================
# ADD APPLICATION ROUTES
# =========================================================

replace(
    "</main>",

    '''  <Routes>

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

      </main>'''
)


# =========================================================
# CHECK EXISTING FILES
# =========================================================

for path in files:

    if path.exists():

        raise SystemExit(
            f"{path} already exists. No changes made."
        )


# =========================================================
# BACKUP EXISTING FRONTEND
# =========================================================

backup = Path(
    "src-backup-"
    + datetime.now().strftime("%Y%m%d-%H%M%S")
)

shutil.copytree(src, backup)


# =========================================================
# SAVE UPDATED FILES
# =========================================================

for path, body in files.items():

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    path.write_text(
        body,
        encoding="utf-8"
    )

app.write_text(
    text,
    encoding="utf-8"
)


# =========================================================
# COMPLETION SUMMARY
# =========================================================

print("=" * 60)
print("KNOWFLOW AI - FRONTEND NAVIGATION")
print("=" * 60)

print("React routing installed.")
print("Sidebar navigation added.")
print("Document Library page created.")
print("Policy Versions page created.")
print("Evaluation Dashboard page created.")
print("Existing chat logic preserved.")

print(f"\nBackup: {backup}")

print("=" * 60)