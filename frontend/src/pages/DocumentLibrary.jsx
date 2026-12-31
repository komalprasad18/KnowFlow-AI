import { useEffect, useState } from "react";

import {
  FileText,
  Search,
  FolderOpen,
  ShieldCheck,
  CalendarDays,
  Layers,
  RefreshCw,
  BookOpen,
} from "lucide-react";

import "../styles/library.css";


// =========================================================
// POLICY STATUS
// =========================================================

function getStatus(row) {
  const today = new Date().toLocaleDateString(
    "sv-SE",
    {
      timeZone: "Asia/Kolkata",
    }
  );

  if (row.valid_to && row.valid_to < today) {
    return "Historical";
  }

  if (row.valid_from && row.valid_from > today) {
    return "Upcoming";
  }

  return "Current";
}


// =========================================================
// DOCUMENT TITLE
// =========================================================

function documentTitle(filename) {
  return filename
    .replace(/^\d+_/, "")
    .replace(/\.pdf$/i, "")
    .replaceAll("_", " ");
}


// =========================================================
// DOCUMENT LIBRARY
// =========================================================

export default function DocumentLibrary() {
  const [rows, setRows] = useState(null);

  const [error, setError] = useState("");

  const [attempt, setAttempt] = useState(0);

  const [query, setQuery] = useState("");

  const [category, setCategory] = useState("");

  const [status, setStatus] = useState("");


  // =======================================================
  // LOAD AUTHORIZED DOCUMENTS
  // =======================================================

  useEffect(() => {
    const controller = new AbortController();

    async function loadDocuments() {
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
          if (response.status === 401) {
            throw new Error(
              "Workspace authentication failed."
            );
          }

          if (response.status === 403) {
            throw new Error(
              "You do not have permission to access this library."
            );
          }

          throw new Error(
            `Library unavailable (${response.status}).`
          );
        }

        const data = await response.json();

        if (!Array.isArray(data)) {
          throw new Error(
            "Invalid document library response."
          );
        }

        if (!controller.signal.aborted) {
          setRows(data);
        }
      } catch (error) {
        if (controller.signal.aborted) {
          return;
        }

        if (error.name === "TimeoutError") {
          setError(
            "Loading documents took too long."
          );
        } else {
          setError(error.message);
        }
      }
    }

    loadDocuments();

    return () => controller.abort();

  }, [attempt]);


  // =======================================================
  // ERROR STATE
  // =======================================================

  if (error) {
    return (
      <section className="feed library">
        <div
          className="library-empty"
          role="alert"
        >
          <FolderOpen size={42} />

          <h2>Unable to load documents</h2>

          <p>{error}</p>

          <button
            className="library-retry"
            onClick={() => {
              setError("");

              setAttempt(
                (value) => value + 1
              );
            }}
          >
            <RefreshCw size={16} />

            Retry
          </button>
        </div>
      </section>
    );
  }


  // =======================================================
  // LOADING STATE
  // =======================================================

  if (!rows) {
    return (
      <section
        className="feed library"
        role="status"
      >
        <div className="library-empty">
          <BookOpen size={38} />

          <p className="loading">
            Loading authorized documents…
          </p>
        </div>
      </section>
    );
  }


  // =======================================================
  // DOCUMENT STATISTICS
  // =======================================================

  const totalDocuments = new Set(
    rows.map((row) => row.source_file)
  ).size;

  const totalVersions = new Set(
    rows.map((row) => row.record_id)
  ).size;

  const categories = [
    ...new Set(
      rows.map((row) => row.category)
    ),
  ].sort();


  // =======================================================
  // SEARCH AND FILTERING
  // =======================================================

  const terms = query
    .trim()
    .toLowerCase()
    .split(/\s+/);

  const matches = rows.filter((row) => {
    const searchableText = [
      row.source_file,
      row.policy_id,
      row.record_id,
      row.category,
      row.section_number,
      row.section_title,
      row.text,
    ]
      .join(" ")
      .toLowerCase();

    const matchesSearch = terms.every(
      (term) => searchableText.includes(term)
    );

    const matchesCategory =
      !category || row.category === category;

    const matchesStatus =
      !status || getStatus(row) === status;

    return (
      matchesSearch &&
      matchesCategory &&
      matchesStatus
    );
  });


  // =======================================================
  // GROUP SECTIONS BY DOCUMENT
  // =======================================================

  const files = new Map();

  for (const row of matches) {
    if (!files.has(row.source_file)) {
      files.set(row.source_file, []);
    }

    files.get(row.source_file).push(row);
  }


  // =======================================================
  // RESET FILTERS
  // =======================================================

  function resetFilters() {
    setQuery("");
    setCategory("");
    setStatus("");
  }


  // =======================================================
  // USER INTERFACE
  // =======================================================

  return (
    <section className="feed library">
      <div className="library-container">

        {/* PAGE HEADING */}

        <div className="library-heading">
          <h1>Document Library</h1>

          <p>
            Explore company policies, historical
            records and authorized policy sections.
          </p>
        </div>


        {/* SUMMARY CARDS */}

        <div className="library-stats">

          <div className="library-stat">
            <div className="library-stat-icon">
              <FileText size={22} />
            </div>

            <div>
              <small>Documents</small>

              <b>{totalDocuments}</b>
            </div>
          </div>

          <div className="library-stat">
            <div className="library-stat-icon">
              <Layers size={22} />
            </div>

            <div>
              <small>Policy versions</small>

              <b>{totalVersions}</b>
            </div>
          </div>

          <div className="library-stat">
            <div className="library-stat-icon">
              <BookOpen size={22} />
            </div>

            <div>
              <small>Accessible sections</small>

              <b>{rows.length}</b>
            </div>
          </div>

        </div>


        {/* SEARCH AND FILTERS */}

        <div className="library-filters">

          <div className="library-search">
            <Search size={18} />

            <input
              type="search"
              placeholder="Search policies, keywords or policy IDs..."
              aria-label="Search documents"
              value={query}
              onChange={(event) =>
                setQuery(event.target.value)
              }
            />
          </div>

          <select
            aria-label="Filter by category"
            value={category}
            onChange={(event) =>
              setCategory(event.target.value)
            }
          >
            <option value="">
              All categories
            </option>

            {categories.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by policy status"
            value={status}
            onChange={(event) =>
              setStatus(event.target.value)
            }
          >
            <option value="">All versions</option>

            <option value="Current">
              Current
            </option>

            <option value="Historical">
              Historical
            </option>

            <option value="Upcoming">
              Upcoming
            </option>
          </select>

        </div>


        {/* RESULTS SUMMARY */}

        <div className="library-results">
          <small role="status">
            {files.size} documents ·{" "}
            {matches.length} sections
          </small>

          {(query || category || status) && (
            <button onClick={resetFilters}>
              Clear filters
            </button>
          )}
        </div>


        {/* EMPTY STATE */}

        {!matches.length && (
          <div className="library-empty">
            <FolderOpen size={42} />

            <h2>No documents found</h2>

            <p>
              {rows.length
                ? "Try another keyword or category."
                : "No policy sections are available to your role."}
            </p>
          </div>
        )}


        {/* DOCUMENT LIST */}

        <div className="library-list">

          {[...files].map(
            ([filename, sections]) => {

              const documentCategories = [
                ...new Set(
                  sections.map(
                    (section) => section.category
                  )
                ),
              ];

              const documentStatuses = [
                ...new Set(
                  sections.map(getStatus)
                ),
              ];

              return (
                <details
                  className="library-document"
                  key={filename}
                >
                  <summary>

                    <div className="library-document-row">

                      <div className="library-file-icon">
                        <FileText size={24} />
                      </div>

                      <div className="library-document-info">

                        <b>
                          {documentTitle(filename)}
                        </b>

                        <small>
                          {documentCategories.join(" · ")}
                          {" · "}
                          {sections.length} sections
                        </small>

                      </div>

                      <div className="library-badges">

                        {documentStatuses.map(
                          (item) => (
                            <span
                              key={item}
                              className={
                                "library-badge " + item
                              }
                            >
                              {item}
                            </span>
                          )
                        )}

                      </div>

                    </div>

                  </summary>


                  {/* FILE INFORMATION */}

                  <div className="library-file-details">
                    <small>
                      <FileText size={14} />

                      {filename}
                    </small>
                  </div>


                  {/* AUTHORIZED SECTIONS */}

                  {sections.map((row) => (
                    <details
                      key={row.chunk_id}
                      className="library-section"
                    >
                      <summary>
                        §{row.section_number}
                        {" · "}
                        {row.section_title}
                      </summary>

                      <div className="library-section-meta">

                        <small>
                          <Layers size={14} />

                          {row.record_id}
                          {" · "}
                          Page {row.page_number}
                        </small>

                        <small>
                          <CalendarDays size={14} />

                          Valid from {row.valid_from}

                          {row.valid_to &&
                            ` through ${row.valid_to}`}
                        </small>

                      </div>

                      <div className="library-content">
                        {row.text}
                      </div>

                    </details>
                  ))}

                </details>
              );
            }
          )}

        </div>


        {/* SECURITY INFORMATION */}

        <div className="library-security">
          <ShieldCheck size={17} />

          Only policy sections authorized for your
          workspace are displayed.
        </div>

      </div>
    </section>
  );
}