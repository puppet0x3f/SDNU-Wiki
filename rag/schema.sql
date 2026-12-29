PRAGMA foreign_keys = ON;
CREATE TABLE docs (
    doc_id TEXT PRIMARY KEY,
    doc_rev TEXT NOT NULL,
    domain TEXT NOT NULL CHECK(domain IN ('course','notice')),
    title TEXT NOT NULL,
    allow_external INTEGER NOT NULL CHECK(allow_external = 0),
    meta_json TEXT NOT NULL
);
CREATE TABLE chunks (
    row_id INTEGER PRIMARY KEY,
    chunk_id TEXT UNIQUE NOT NULL,
    doc_id TEXT NOT NULL REFERENCES docs(doc_id),
    kind TEXT NOT NULL,
    body TEXT NOT NULL,
    locator_json TEXT NOT NULL,
    vector_row INTEGER
);
CREATE INDEX chunks_doc ON chunks(doc_id);
CREATE VIRTUAL TABLE fts USING fts5(title_terms, heading_terms, body_terms, tokenize='unicode61');
CREATE TABLE snapshot (manifest TEXT NOT NULL);
