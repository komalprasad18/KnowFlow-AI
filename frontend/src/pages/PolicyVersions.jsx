import { useEffect, useState } from "react";

import {
  History,
  CalendarDays,
  FileText,
  GitCompareArrows,
  BookOpen,
  ShieldCheck,
  AlertTriangle,
  RefreshCw,
} from "lucide-react";

import "../styles/versions.css";


// =========================================================
// GROUP DOCUMENT SECTIONS BY POLICY VERSION
// =========================================================

function groupVersions(rows) {
  const map = new Map();

  for (const row of rows) {
    if (!map.has(row.record_id)) {
      map.set(row.record_id, {
        ...row,
        sections: [],
      });
    }

    map.get(row.record_id).sections.push(row);
  }

  return [...map.values()].sort((a, b) =>
    a.valid_from.localeCompare(b.valid_from)
  );
}


// =========================================================
// FIND APPLICABLE POLICY VERSION
// =========================================================

function versionsAtDate(versions, date) {
  return versions.filter(
    (version) =>
      version.valid_from <= date &&
      (!version.valid_to ||
        date <= version.valid_to)
  );
}


// =========================================================
// FORMAT DATE
// =========================================================

function formatDate(value) {
  if (!value) {
    return "Ongoing";
  }

  return new Date(
    value + "T00:00:00"
  ).toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}


// =========================================================
// POLICY STATUS
// =========================================================

function getStatus(version) {
  const today = new Date().toLocaleDateString(
    "sv-SE",
    {
      timeZone: "Asia/Kolkata",
    }
  );

  if (
    version.valid_to &&
    version.valid_to < today
  ) {
    return "Historical";
  }

  if (version.valid_from > today) {
    return "Upcoming";
  }

  return "Current";
}


// =========================================================
// EXTRACT STRUCTURED REVISION TABLE
// =========================================================

function extractRevision(previous, current) {
  for (const source of previous.sections) {
    const lines = source.text
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);

    const index = lines.indexOf(
      "Previous v" + previous.version
    );

    if (index < 0) {
      continue;
    }

    const currentHeader =
      "Current v" + current.version + " from ";

    if (
      !lines[index + 1]?.startsWith(
        currentHeader
      )
    ) {
      continue;
    }

    const changes = [];

    for (
      let i = index + 2;
      i + 2 < lines.length;
      i += 3
    ) {
      const row = lines.slice(i, i + 3);

      const validValues = row
        .slice(1)
        .every(
          (value) =>
            value.length <= 60 &&
            /\d/.test(value)
        );

      if (
        row[0].length > 60 ||
        !validValues
      ) {
        break;
      }

      changes.push({
        item: row[0],
        previous: row[1],
        current: row[2],
      });
    }

    if (changes.length > 0) {
      return {
        changes,
        source,
      };
    }
  }

  return null;
}


// =========================================================
// ORIGINAL POLICY EVIDENCE
// =========================================================

function PolicyEvidence({ version }) {
  return (
    <div className="pv-card">

      <div className="pv-card-header">
        <FileText size={19} />

        <strong>
          {version.record_id}
        </strong>
      </div>

      <small>
        {formatDate(version.valid_from)}

        {" — "}

        {formatDate(version.valid_to)}
      </small>

      {version.sections.map((section) => (
        <details key={section.chunk_id}>

          <summary>
            §{section.section_number}

            {" · "}

            {section.section_title}
          </summary>

          <small>
            {section.source_file}

            {" · "}

            Page {section.page_number}
          </small>

          <div className="pv-original-text">
            {section.text}
          </div>

        </details>
      ))}

    </div>
  );
}


// =========================================================
// POLICY COMPARISON
// =========================================================

function PolicyComparison({ versions }) {
  const [firstDate, setFirstDate] = useState(
    versions[0].valid_from
  );

  const [secondDate, setSecondDate] = useState(
    versions.at(-1).valid_from
  );

  const previousMatches = versionsAtDate(
    versions,
    firstDate
  );

  const currentMatches = versionsAtDate(
    versions,
    secondDate
  );

  const previous = previousMatches[0];

  const current = currentMatches[0];

  let warning = "";

  if (
    !firstDate ||
    !secondDate ||
    firstDate > secondDate
  ) {
    warning =
      "Choose two dates in chronological order.";
  } else if (
    previousMatches.length > 1 ||
    currentMatches.length > 1
  ) {
    warning =
      "Overlapping policy versions detected. " +
      "Review the effective dates before relying on a rule.";
  } else if (!previous || !current) {
    warning =
      "No accessible policy version covers one or both selected dates.";
  }

  const sameVersion =
    !warning &&
    previous.record_id === current.record_id;

  const revision =
    !warning && !sameVersion
      ? extractRevision(previous, current)
      : null;


  return (
    <>

      {/* VERSION HISTORY */}

      <div className="pv-heading">
        <History size={20} />

        <h2>Version history</h2>
      </div>

      <div className="pv-grid">

        {versions.map((version) => {
          const status = getStatus(version);

          return (
            <div
              key={version.record_id}
              className="pv-card"
            >
              <div className="pv-version-top">

                <strong>
                  {version.record_id}
                </strong>

                <span
                  className={
                    "pv-status " + status
                  }
                >
                  {status}
                </span>

              </div>

              <small>
                <CalendarDays size={15} />

                {formatDate(version.valid_from)}

                {" — "}

                {formatDate(version.valid_to)}
              </small>

              <small>
                <FileText size={15} />

                {version.source_file}
              </small>

              <small>
                <BookOpen size={15} />

                {version.sections.length} accessible
                sections
              </small>

            </div>
          );
        })}

      </div>


      {/* DATE SELECTION */}

      <div className="pv-heading">
        <GitCompareArrows size={20} />

        <h2>Compare effective dates</h2>
      </div>

      <div className="pv-grid">

        <label className="pv-field">
          Earlier date

          <input
            type="date"
            value={firstDate}
            onChange={(event) =>
              setFirstDate(event.target.value)
            }
          />
        </label>

        <label className="pv-field">
          Later date

          <input
            type="date"
            value={secondDate}
            onChange={(event) =>
              setSecondDate(event.target.value)
            }
          />
        </label>

      </div>


      {/* VALIDATION WARNING */}

      {warning ? (
        <div
          className="pv-warning"
          role="status"
        >
          <AlertTriangle size={18} />

          {warning}
        </div>
      ) : (
        <>

          {/* SAME VERSION */}

          {sameVersion ? (
            <div className="pv-information">
              <ShieldCheck size={19} />

              Both selected dates use{" "}
              {previous.record_id}. No policy
              version transition occurred between
              these dates.
            </div>
          ) : revision ? (

            <>

              {/* COMPARISON TABLE */}

              <div className="pv-heading">
                <GitCompareArrows size={20} />

                <h2>Policy changes</h2>

                <span className="pv-count">
                  {revision.changes.length} items
                </span>
              </div>

              <div className="pv-table-container">

                <table className="pv-table">

                  <thead>
                    <tr>
                      <th>Policy item</th>

                      <th>
                        {previous.record_id}
                      </th>

                      <th>
                        {current.record_id}
                      </th>
                    </tr>
                  </thead>

                  <tbody>

                    {revision.changes.map(
                      (change, index) => (
                        <tr key={index}>

                          <td>
                            {change.item}
                          </td>

                          <td className="pv-previous">
                            {change.previous}
                          </td>

                          <td
                            className={
                              change.previous !==
                              change.current
                                ? "pv-changed"
                                : ""
                            }
                          >
                            {change.current}
                          </td>

                        </tr>
                      )
                    )}

                  </tbody>

                </table>

              </div>


              {/* REVISION SOURCE */}

              <details className="pv-revision-source">

                <summary>
                  <FileText size={16} />

                  {" "}View revision evidence
                </summary>

                <small>
                  {revision.source.source_file}

                  {" · "}

                  Page {revision.source.page_number}

                  {" · "}

                  §{revision.source.section_number}
                </small>

                <div className="pv-original-text">
                  {revision.source.text}
                </div>

              </details>

            </>

          ) : (

            <div className="pv-information">
              No matching structured revision
              table was found. Review the
              original policy sections below.
            </div>

          )}


          {/* SIDE-BY-SIDE ORIGINAL EVIDENCE */}

          <div className="pv-heading">
            <BookOpen size={20} />

            <h2>Original policy evidence</h2>
          </div>

          <div className="pv-grid">

            <PolicyEvidence
              version={previous}
            />

            {!sameVersion && (
              <PolicyEvidence
                version={current}
              />
            )}

          </div>

        </>
      )}

    </>
  );
}


// =========================================================
// MAIN POLICY VERSIONS PAGE
// =========================================================

export default function PolicyVersions() {
  const [versions, setVersions] =
    useState(null);

  const [policy, setPolicy] =
    useState("");

  const [error, setError] =
    useState(false);

  const [retry, setRetry] =
    useState(0);


  // =======================================================
  // LOAD AUTHORIZED POLICY DATA
  // =======================================================

  useEffect(() => {
    const controller = new AbortController();

    async function loadPolicies() {
      try {
        const response = await fetch(
          "/api/documents",
          {
            cache: "no-store",

            signal: AbortSignal.any([
              controller.signal,
              AbortSignal.timeout(10000),
            ]),
          }
        );

        if (!response.ok) {
          throw new Error(
            "Policy data unavailable."
          );
        }

        const data = await response.json();

        if (!Array.isArray(data)) {
          throw new Error(
            "Invalid policy data."
          );
        }

        if (!controller.signal.aborted) {
          setVersions(groupVersions(data));

          setPolicy(
            data[0]?.policy_id || ""
          );
        }
      } catch {
        if (!controller.signal.aborted) {
          setError(true);
        }
      }
    }

    loadPolicies();

    return () => controller.abort();

  }, [retry]);


  // =======================================================
  // POLICY IDENTIFIERS
  // =======================================================

  const policyIds = [
    ...new Set(
      versions?.map(
        (version) => version.policy_id
      )
    ),
  ];


  // =======================================================
  // USER INTERFACE
  // =======================================================

  return (
    <section className="feed pv">

      <div className="pv-container">

        <div className="pv-page-heading">

          <h1>Policy Versions</h1>

          <p>
            Explore policy history, compare
            effective dates and review changes
            across document versions.
          </p>

        </div>


        {/* ERROR STATE */}

        {error ? (

          <div className="pv-empty" role="alert">

            <AlertTriangle size={38} />

            <p>Unable to load policy versions.</p>

            <button
              onClick={() => {
                setError(false);

                setRetry(
                  (value) => value + 1
                );
              }}
            >
              <RefreshCw size={16} />

              Retry
            </button>

          </div>

        ) : !versions ? (

          <div
            className="pv-empty"
            role="status"
          >
            <History size={38} />

            <p className="loading">
              Loading policy versions…
            </p>
          </div>

        ) : !versions.length ? (

          <div className="pv-empty">
            No accessible policy versions.
          </div>

        ) : (

          <>

            {/* POLICY SELECTION */}

            <label className="pv-field">

              Select policy

              <select
                value={policy}
                onChange={(event) =>
                  setPolicy(event.target.value)
                }
              >

                {policyIds.map((id) => (
                  <option key={id} value={id}>

                    {id}

                    {" — "}

                    {
                      versions.find(
                        (version) =>
                          version.policy_id === id
                      ).category
                    }

                  </option>
                ))}

              </select>

            </label>


            {/* COMPARISON COMPONENT */}

            <PolicyComparison
              key={policy}
              versions={versions.filter(
                (version) =>
                  version.policy_id === policy
              )}
            />


            {/* SECURITY FOOTER */}

            <div className="pv-footer">
              <ShieldCheck size={17} />

              Comparisons use authorized policy
              records. Review the original
              evidence for applicable conditions
              and exceptions.
            </div>

          </>

        )}

      </div>

    </section>
  );
}