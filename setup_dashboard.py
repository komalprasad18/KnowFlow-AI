from pathlib import Path
from datetime import datetime

import ast
import shutil


# =========================================================
# PROJECT PATHS
# =========================================================

ROOT = Path(__file__).resolve().parent

MAIN_FILE = ROOT / "api" / "main.py"

REVIEW_FILE = ROOT / "api" / "review.py"

EVALUATION_FILE = (
    ROOT
    / "frontend"
    / "src"
    / "pages"
    / "Evaluation.jsx"
)


# =========================================================
# CHECK REQUIRED FILES
# =========================================================

for path in (

    MAIN_FILE,

    REVIEW_FILE,

    EVALUATION_FILE
):

    if not path.exists():

        raise SystemExit(
            f"Missing file: {path}"
        )


# =========================================================
# READ EXISTING CODE
# =========================================================

main_code = MAIN_FILE.read_text(
    encoding="utf-8-sig"
)

evaluation_code = EVALUATION_FILE.read_text(
    encoding="utf-8-sig"
)


# =========================================================
# PREVENT DUPLICATE INSTALLATION
# =========================================================

if "app.include_router(review_router)" in main_code:

    raise SystemExit(
        "Dashboard backend is already installed."
    )

if "/api/review/" in evaluation_code:

    raise SystemExit(
        "Dashboard frontend is already installed."
    )


# =========================================================
# VALIDATE EXISTING FRONTEND
# =========================================================

marker = "export default function Evaluation() {"

if evaluation_code.count(marker) != 1:

    raise SystemExit(
        "Unexpected Evaluation.jsx structure. "
        "No changes made."
    )

if "function Report(" not in evaluation_code:

    raise SystemExit(
        "Existing dashboard charts were not found."
    )

old_import = 'import { useState } from "react";'

if old_import not in evaluation_code:

    raise SystemExit(
        "Unexpected React imports. No changes made."
    )


# =========================================================
# REGISTER FASTAPI ROUTER
# =========================================================

main_code += '''

# =========================================================
# PROTECTED EVALUATION DASHBOARD
# =========================================================

from api.review import router as review_router

app.include_router(review_router)
'''


# =========================================================
# VALIDATE PYTHON SYNTAX
# =========================================================

ast.parse(main_code)

ast.parse(
    REVIEW_FILE.read_text(
        encoding="utf-8-sig"
    )
)


# =========================================================
# UPDATE REACT IMPORTS
# =========================================================

evaluation_code = evaluation_code.replace(

    old_import,

    'import { useState, useEffect, useRef } from "react";',

    1
)


# =========================================================
# RETAIN EXISTING REPORT AND CHART COMPONENTS
# =========================================================

evaluation_code = evaluation_code.split(
    marker,
    1
)[0]


# =========================================================
# NEW AUTOMATIC DASHBOARD COMPONENT
# =========================================================

evaluation_code += '''
export default function Evaluation() {
  const [page, setPage] = useState({
    mode: "loading",
  });

  const [busy, setBusy] = useState(false);

  const request = useRef(null);

  const timer = useRef(null);


  // =======================================================
  // LOAD REPORT AND AUTHENTICATE REVIEWER
  // =======================================================

  async function load(
    action = "report",
    password = ""
  ) {
    request.current?.abort();

    const controller = new AbortController();

    request.current = controller;

    const signal = AbortSignal.any([
      controller.signal,
      AbortSignal.timeout(12000),
    ]);

    setBusy(true);

    async function call(path, options = {}) {
      const response = await fetch(
        "/api/review/" + path,
        {
          ...options,

          signal,

          credentials: "same-origin",

          cache: "no-store",
        }
      );

      const body = await response
        .json()
        .catch(() => ({}));

      if (!response.ok) {
        const message =
          typeof body.detail === "string"
            ? body.detail
            : "Request failed (" +
              response.status +
              ")";

        throw Object.assign(
          new Error(message),
          {
            status: response.status,
          }
        );
      }

      return body;
    }

    try {

      // Logout

      if (action === "logout") {
        clearTimeout(timer.current);

        setPage({
          mode: "login",
        });

        await call("logout", {
          method: "POST",
        });

        return;
      }


      // Login

      if (action === "login") {
        await call("login", {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            password,
          }),
        });
      }


      // Fetch the latest generated report

      const result = await call("report");

      if (controller.signal.aborted) {
        return;
      }

      if (
        result.report?.format !== "knowflow-1"
      ) {
        throw new Error(
          "Invalid evaluation report."
        );
      }

      setPage({
        mode: "ready",
        ...result,
      });

      clearTimeout(timer.current);

      timer.current = setTimeout(() => {
        setPage({
          mode: "login",

          error:
            "Session expired. Sign in again.",
        });
      }, result.ttl * 1000);

    } catch (error) {

      if (controller.signal.aborted) {
        return;
      }

      setPage({
        mode:
          error.status === 401 ||
          (action === "login" &&
            error.status !== 404)
            ? "login"
            : "error",

        error:
          action === "logout"
            ? "Sign-out could not be confirmed. Retry."
            : error.status === 401 &&
                action === "report"
              ? ""
              : error.message,
      });

    } finally {

      if (!controller.signal.aborted) {
        setBusy(false);
      }
    }
  }


  // =======================================================
  // AUTOMATIC REPORT LOADING
  // =======================================================

  useEffect(() => {
    load();

    return () => {
      request.current?.abort();

      clearTimeout(timer.current);
    };
  }, []);


  // =======================================================
  // USER INTERFACE
  // =======================================================

  return (
    <section className="feed evaluation">

      <div className="eval-container">

        {page.error && (
          <div
            className="eval-warning"
            role="alert"
          >
            {page.error}
          </div>
        )}


        {/* LOADING STATE */}

        {page.mode === "loading" ? (

          <div className="eval-empty">
            <p className="loading">
              Checking reviewer access…
            </p>
          </div>


        ) : page.mode === "login" ? (


          /* REVIEWER LOGIN */

          <div
            className="eval-panel"
            style={{
              maxWidth: 460,
              margin: "80px auto",
              padding: 30,
            }}
          >

            <ShieldCheck
              size={38}
              color="#afa7ff"
            />

            <h2>Reviewer sign-in</h2>

            <p>
              Evaluation reports are restricted
              to authorized reviewers.
            </p>

            <form
              style={{
                flexWrap: "wrap",
                marginTop: 20,
              }}

              onSubmit={(event) => {
                event.preventDefault();

                const field =
                  event.currentTarget.elements
                    .namedItem("password");

                load("login", field.value);

                field.value = "";
              }}
            >

              <input
                type="password"
                name="password"
                autoComplete="current-password"
                placeholder="Reviewer password"
                aria-label="Reviewer password"
                required
                maxLength={256}

                style={{
                  flex: "1 1 180px",
                  minWidth: 0,
                  padding: 12,
                  color: "white",
                  background: "#101827",
                  border: "1px solid #475569",
                  borderRadius: 8,
                }}
              />

              <button
                type="submit"
                disabled={busy}
              >
                {busy
                  ? "Signing in…"
                  : "Sign in"}
              </button>

            </form>

            <small style={{ marginTop: 18 }}>
              Reviewer sessions expire after
              30 minutes.
            </small>

          </div>


        ) : (


          /* AUTHORIZED DASHBOARD */

          <>

            <div
              className="eval-import"
              style={{ flexWrap: "wrap" }}
            >

              <ShieldCheck
                size={25}
                color="#6ee7bf"
              />

              <div
                style={{
                  marginRight: "auto",
                }}
              >

                <strong>
                  Evaluation report
                </strong>

                {page.updated && (
                  <small>

                    Last updated{" "}

                    {new Date(
                      page.updated
                    ).toLocaleString("en-IN")}

                  </small>
                )}

              </div>

              <button
                disabled={busy}
                onClick={() => load()}

                style={{
                  background: "#6451dc",
                  color: "white",
                  padding: "10px 18px",
                }}
              >

                {busy
                  ? "Refreshing…"
                  : "Refresh"}

              </button>

              <button
                disabled={busy}
                onClick={() => load("logout")}

                style={{
                  border: "1px solid #475569",
                  padding: "10px 18px",
                }}
              >

                Sign out

              </button>

            </div>


            {/* EXISTING CHARTS */}

            {page.report && (
              <Report data={page.report} />
            )}

          </>

        )}

      </div>

    </section>
  );
}
'''


# =========================================================
# CREATE BACKUP
# =========================================================

backup_dir = ROOT / (
    "dashboard_backup_"
    + datetime.now().strftime("%Y%m%d_%H%M%S")
)

backup_dir.mkdir()

shutil.copy2(
    MAIN_FILE,
    backup_dir / "main.py"
)

shutil.copy2(
    EVALUATION_FILE,
    backup_dir / "Evaluation.jsx"
)


# =========================================================
# WRITE UPDATED FILES
# =========================================================

MAIN_FILE.write_text(
    main_code,
    encoding="utf-8"
)

EVALUATION_FILE.write_text(
    evaluation_code,
    encoding="utf-8"
)


# =========================================================
# COMPLETION SUMMARY
# =========================================================

print("=" * 65)
print("KNOWFLOW AI - DASHBOARD UPDATE")
print("=" * 65)

print("Reviewer authentication installed.")
print("Automatic report loading installed.")
print("Refresh button installed.")
print("Manual file selection removed.")
print("Duplicate page heading removed.")
print("Existing charts preserved.")
print("Existing RAG endpoints preserved.")

print("-" * 65)

print("Backup:", backup_dir)

print("=" * 65)