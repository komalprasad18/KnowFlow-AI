PRAGMA foreign_keys = ON;

-- USER ROLES
CREATE TABLE IF NOT EXISTS roles (

    role TEXT PRIMARY KEY,

    description TEXT NOT NULL
);


-- USER ACCOUNTS
CREATE TABLE IF NOT EXISTS users (

    user_id INTEGER PRIMARY KEY AUTOINCREMENT,

    username TEXT NOT NULL UNIQUE COLLATE NOCASE,

    password_hash TEXT NOT NULL,

    role TEXT NOT NULL,

    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1)),

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (role) REFERENCES roles(role)
);


-- POLICY VERSIONS
CREATE TABLE IF NOT EXISTS policy_versions (

    record_id TEXT PRIMARY KEY,

    policy_id TEXT NOT NULL,

    version TEXT NOT NULL,

    category TEXT NOT NULL,

    source_file TEXT NOT NULL,

    source_document_id TEXT NOT NULL,

    valid_from TEXT NOT NULL,

    valid_to TEXT,

    status TEXT NOT NULL
        CHECK (status IN ('active', 'superseded')),

    source_type TEXT NOT NULL,

    UNIQUE (policy_id, version),

    CHECK (valid_to IS NULL OR valid_to >= valid_from)
);


-- POLICY CHUNKS
CREATE TABLE IF NOT EXISTS policy_chunks (

    chunk_id TEXT PRIMARY KEY,

    record_id TEXT NOT NULL,

    page_number INTEGER NOT NULL
        CHECK (page_number > 0),

    section_number TEXT NOT NULL,

    section_title TEXT NOT NULL,

    chunk_type TEXT NOT NULL
        CHECK (
            chunk_type IN (
                'active_provision',
                'historical_provision',
                'revision_comparison'
            )
        ),

    text TEXT NOT NULL,

    page_context TEXT,

    FOREIGN KEY (record_id)
        REFERENCES policy_versions(record_id)
        ON DELETE CASCADE
);


-- CHUNK-LEVEL ACCESS CONTROL
CREATE TABLE IF NOT EXISTS chunk_permissions (

    chunk_id TEXT NOT NULL,

    role TEXT NOT NULL,

    PRIMARY KEY (chunk_id, role),

    FOREIGN KEY (chunk_id)
        REFERENCES policy_chunks(chunk_id)
        ON DELETE CASCADE,

    FOREIGN KEY (role)
        REFERENCES roles(role)
);


-- INDEXES
CREATE INDEX IF NOT EXISTS idx_policy_dates
ON policy_versions(valid_from, valid_to);

CREATE INDEX IF NOT EXISTS idx_chunks_record
ON policy_chunks(record_id);

CREATE INDEX IF NOT EXISTS idx_permissions_role
ON chunk_permissions(role);


-- INITIAL ROLES
INSERT OR IGNORE INTO roles (role, description)
VALUES
    ('employee', 'General employee'),
    ('hr_officer', 'Human Resources Officer'),
    ('finance_officer', 'Finance Officer');