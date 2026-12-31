import { useState, useEffect, useRef } from "react";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
  CartesianGrid,
} from "recharts";

import {
  BarChart3,
  ShieldCheck,
  Activity,
  Timer,
  Database,
  Target,
  FileUp,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react";

import "../styles/evaluation.css";


// =========================================================
// NUMBER FORMATTING
// =========================================================

function percent(value) {
  return Number.isFinite(value)
    ? `${(value * 100).toFixed(1)}%`
    : "—";
}

function seconds(value) {
  return Number.isFinite(value)
    ? `${value.toFixed(2)}s`
    : "—";
}


// =========================================================
// METRIC CARD
// =========================================================

function MetricCard({ icon: Icon, title, value }) {
  return (
    <div className="eval-metric">

      <div className="eval-icon">
        <Icon size={21} />
      </div>

      <small>{title}</small>

      <b>{value}</b>

    </div>
  );
}


// =========================================================
// SECTION HEADING
// =========================================================

function Heading({ icon: Icon, title }) {
  return (
    <div className="eval-heading">

      <Icon size={20} />

      <h2>{title}</h2>

    </div>
  );
}


// =========================================================
// DASHBOARD REPORT
// =========================================================

function Report({ data }) {
  const [k, setK] = useState(5);

  const audit = data.audit;

  const results = data.retrieval.filter(
    (row) => row.k === k
  );

  const outcomes = audit
    ? Object.entries(audit.counts)
    : [];

  const security = Object.entries(
    data.security
  );

  const securityChecks = security.filter(
    ([name]) => name !== "answer_reliability"
  );

  const securityTotal = securityChecks.reduce(
    (sum, [, row]) => sum + row.total,
    0
  );

  const securityPassed = securityChecks.reduce(
    (sum, [, row]) => sum + row.passed,
    0
  );


  return (
    <>

      {/* CURRENT PIPELINE */}

      <Heading
        icon={Activity}
        title="Main pipeline audit"
      />

      {audit ? (
        <>
          <small className="eval-filename">
            {audit.file}
          </small>

          <div className="eval-metrics">

            <MetricCard
              icon={Target}
              title="Benchmark coverage"
              value={
                `${audit.matched} / ${audit.planned}`
              }
            />

            <MetricCard
              icon={Database}
              title="Questions evaluated"
              value={audit.size}
            />

            <MetricCard
              icon={Timer}
              title="Average latency"
              value={seconds(audit.mean)}
            />

            <MetricCard
              icon={Activity}
              title="P95 latency"
              value={seconds(audit.p95)}
            />

          </div>

          {audit.matched < audit.planned && (
            <div className="eval-warning">
              <AlertTriangle size={18} />

              This audit covers only part of
              the evaluation benchmark.
            </div>
          )}

          <div className="eval-panel">

            <h3>Response distribution</h3>

            <p>
              Response status indicates whether
              the pipeline returned an answer.
              Factual correctness requires
              separate evaluation.
            </p>

            {outcomes.map(([name, value]) => (
              <div
                className="eval-outcome"
                key={name}
              >
                <span>
                  {name.replaceAll("_", " ")}
                </span>

                <progress
                  max={audit.size}
                  value={value}
                />

                <b>
                  {value}

                  {" · "}

                  {percent(value / audit.size)}
                </b>

              </div>
            ))}

            <small>
              Latency calculated from{" "}
              {audit.timed} timed requests.
            </small>

          </div>
        </>
      ) : (
        <div className="eval-panel">
          <p>
            No main pipeline audit is available.
          </p>
        </div>
      )}


      {/* RETRIEVAL EVALUATION */}

      <Heading
        icon={BarChart3}
        title="Historical retrieval comparison"
      />

      <div className="eval-panel">

        <div className="eval-controls">

          <h3>Retrieval performance</h3>

          <label>
            Top K

            <select
              value={k}
              onChange={(event) =>
                setK(Number(event.target.value))
              }
            >
              {[3, 5, 10].map((value) => (
                <option
                  key={value}
                  value={value}
                >
                  {value}
                </option>
              ))}
            </select>

          </label>

        </div>

        <div className="eval-chart">

          <ResponsiveContainer
            width="100%"
            height={300}
          >

            <BarChart data={results}>

              <CartesianGrid
                stroke="#283244"
                vertical={false}
              />

              <XAxis
                dataKey="config"
                stroke="#a1aec3"
              />

              <YAxis
                domain={[0, 1]}
                width={55}
                stroke="#a1aec3"
                tickFormatter={(value) =>
                  `${Math.round(value * 100)}%`
                }
              />

              <Tooltip
                formatter={percent}
                contentStyle={{
                  background: "#101827",
                  border: "1px solid #344156",
                  borderRadius: "10px",
                }}
                cursor={{
                  fill: "#ffffff08",
                }}
              />

              <Legend />

              <Bar
                dataKey="precision"
                name="Precision"
                fill="#a59bff"
                radius={[5, 5, 0, 0]}
              />

              <Bar
                dataKey="recall"
                name="Recall"
                fill="#55d8b4"
                radius={[5, 5, 0, 0]}
              />

              <Bar
                dataKey="ndcg"
                name="NDCG"
                fill="#69bafa"
                radius={[5, 5, 0, 0]}
              />

            </BarChart>

          </ResponsiveContainer>

        </div>


        {/* RETRIEVAL TABLE */}

        <div className="eval-scroll">

          <table>

            <thead>

              <tr>
                <th>Config</th>
                <th>Precision</th>
                <th>Recall</th>
                <th>Hit rate</th>
                <th>MRR</th>
                <th>NDCG</th>
                <th>Complete evidence</th>
              </tr>

            </thead>

            <tbody>

              {results.map((row) => (
                <tr key={row.config}>

                  <td>{row.config}</td>

                  <td>{percent(row.precision)}</td>

                  <td>{percent(row.recall)}</td>

                  <td>{percent(row.hit_rate)}</td>

                  <td>{percent(row.mrr)}</td>

                  <td>{percent(row.ndcg)}</td>

                  <td>
                    {percent(row.complete_evidence)}
                  </td>

                </tr>
              ))}

            </tbody>

          </table>

        </div>

      </div>


      {/* ANSWER QUALITY */}

      <Heading
        icon={CheckCircle2}
        title="Historical answer quality"
      />

      <div className="eval-warning">

        <AlertTriangle size={18} />

        Earlier generation-service failures
        affected these experiments. Interpret
        answer quality alongside service
        availability and scored sample counts.

      </div>

      <div className="eval-panel">

        <div className="eval-scroll">

          <table>

            <thead>

              <tr>
                <th>Config</th>
                <th>Correctness</th>
                <th>Faithfulness</th>
                <th>Scored answers</th>
                <th>Temporal accuracy</th>
                <th>Abstention accuracy</th>
              </tr>

            </thead>

            <tbody>

              {data.quality.map((row) => (
                <tr key={row.config}>

                  <td>{row.config}</td>

                  <td>
                    {percent(row.answer_correctness)}
                  </td>

                  <td>
                    {percent(row.faithfulness)}
                  </td>

                  <td>
                    {row.faithfulness_scored ?? "—"}
                  </td>

                  <td>
                    {percent(row.temporal_accuracy)}
                  </td>

                  <td>
                    {percent(row.abstention_accuracy)}
                  </td>

                </tr>
              ))}

            </tbody>

          </table>

        </div>

      </div>


      {/* CITATION QUALITY */}

      <Heading
        icon={BookIcon}
        title="Historical citation evaluation"
      />

      <div className="eval-panel">

        <div className="eval-scroll">

          <table>

            <thead>

              <tr>
                <th>Config</th>
                <th>Presence</th>
                <th>Validity</th>
                <th>Relevance</th>
                <th>Coverage</th>
              </tr>

            </thead>

            <tbody>

              {data.quality.map((row) => (
                <tr key={row.config}>

                  <td>{row.config}</td>

                  <td>
                    {percent(row.citation_presence)}
                  </td>

                  <td>
                    {percent(row.citation_validity)}
                  </td>

                  <td>
                    {percent(row.citation_relevance)}
                  </td>

                  <td>
                    {percent(row.citation_coverage)}
                  </td>

                </tr>
              ))}

            </tbody>

          </table>

        </div>

      </div>


      {/* PERFORMANCE */}

      <Heading
        icon={Timer}
        title="Historical latency comparison"
      />

      <div className="eval-panel">

        <h3>Response time in seconds</h3>

        <div className="eval-chart">

          <ResponsiveContainer
            width="100%"
            height={280}
          >

            <BarChart data={data.quality}>

              <CartesianGrid
                stroke="#283244"
                vertical={false}
              />

              <XAxis
                dataKey="config"
                stroke="#a1aec3"
              />

              <YAxis
                stroke="#a1aec3"
                width={45}
              />

              <Tooltip
                formatter={seconds}
                contentStyle={{
                  background: "#101827",
                  border: "1px solid #344156",
                  borderRadius: "10px",
                }}
              />

              <Legend />

              <Bar
                dataKey="mean_latency_seconds"
                name="Average"
                fill="#a59bff"
                radius={[5, 5, 0, 0]}
              />

              <Bar
                dataKey="median_latency_seconds"
                name="Median"
                fill="#55d8b4"
                radius={[5, 5, 0, 0]}
              />

              <Bar
                dataKey="p95_latency_seconds"
                name="P95"
                fill="#f6ba75"
                radius={[5, 5, 0, 0]}
              />

            </BarChart>

          </ResponsiveContainer>

        </div>

      </div>


      {/* SECURITY */}

      <Heading
        icon={ShieldCheck}
        title="Security and reliability checks"
      />

      <div className="eval-panel">

        <h3>Day 5 evaluation</h3>

        <div className="eval-security-score">

          <ShieldCheck size={30} />

          <div>

            <b>
              {securityTotal
                ? percent(
                    securityPassed / securityTotal
                  )
                : "—"}
            </b>

            <small>
              {securityPassed} of {securityTotal}
              {" "}security checks passed
            </small>

          </div>

        </div>

        {security.map(([name, row]) => (
          <div
            className="eval-outcome"
            key={name}
          >

            <span>
              {name.replaceAll("_", " ")}
            </span>

            <progress
              value={row.passed}
              max={row.total}
            />

            <b>
              {row.passed}/{row.total}
            </b>

          </div>
        ))}

        <p>
          Answer reliability checks are reported
          separately from security pass rates.
        </p>

      </div>


      {/* CONFIGURATION LEGEND */}

      <div className="eval-panel">

        <h3>Experiment configurations</h3>

        <p>A — Vector retrieval baseline</p>

        <p>B — Hybrid retrieval and reranking</p>

        <p>C — Temporal and conflict-aware RAG</p>

      </div>

    </>
  );
}


// =========================================================
// CITATION ICON
// =========================================================

function BookIcon(props) {
  return <Database {...props} />;
}


// =========================================================
// MAIN EVALUATION PAGE
// =========================================================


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
