-- ============================================================
-- Automated Fact-Checker for Vernacular News
-- Database Schema (SQLite)
-- ============================================================

PRAGMA foreign_keys = ON;

-- Languages supported
CREATE TABLE IF NOT EXISTS languages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,        -- e.g. 'hi', 'bn', 'ta'
    name TEXT NOT NULL,               -- e.g. 'Hindi', 'Bengali'
    script TEXT NOT NULL,             -- e.g. 'Devanagari', 'Bengali'
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Source categories for claims
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,        -- e.g. 'Politics', 'Health', 'Science'
    icon TEXT,
    color TEXT
);

-- Claim submissions
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    original_text TEXT NOT NULL,
    translated_text TEXT,             -- English translation
    language_id INTEGER NOT NULL REFERENCES languages(id),
    category_id INTEGER REFERENCES categories(id),
    source_url TEXT,
    submitted_by TEXT,                -- IP or user identifier
    platform TEXT,                    -- 'whatsapp', 'twitter', 'facebook', etc.
    status TEXT DEFAULT 'pending' CHECK(status IN ('pending','processing','completed','failed')),
    priority INTEGER DEFAULT 0,       -- 0=normal, 1=high, 2=urgent
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Fact-check verdicts
CREATE TABLE IF NOT EXISTS verdicts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id INTEGER NOT NULL UNIQUE REFERENCES claims(id) ON DELETE CASCADE,
    verdict TEXT NOT NULL CHECK(verdict IN ('true','false','misleading','unverified','satire','outdated')),
    confidence_score REAL NOT NULL CHECK(confidence_score BETWEEN 0 AND 1),
    explanation TEXT NOT NULL,
    explanation_vernacular TEXT,      -- Explanation in original language
    methodology TEXT,
    checked_by TEXT DEFAULT 'ai',     -- 'ai', 'human', 'hybrid'
    ai_model TEXT,
    processing_time_ms INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Evidence sources
CREATE TABLE IF NOT EXISTS evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    verdict_id INTEGER NOT NULL REFERENCES verdicts(id) ON DELETE CASCADE,
    source_name TEXT NOT NULL,
    source_url TEXT,
    snippet TEXT,
    relevance_score REAL CHECK(relevance_score BETWEEN 0 AND 1),
    evidence_type TEXT CHECK(evidence_type IN ('supporting','contradicting','neutral')),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Similar/duplicate claims cluster
CREATE TABLE IF NOT EXISTS claim_clusters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    representative_claim_id INTEGER REFERENCES claims(id),
    cluster_name TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS claim_cluster_members (
    cluster_id INTEGER REFERENCES claim_clusters(id),
    claim_id INTEGER REFERENCES claims(id),
    similarity_score REAL,
    PRIMARY KEY (cluster_id, claim_id)
);

-- Feedback from users on verdicts
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    verdict_id INTEGER NOT NULL REFERENCES verdicts(id) ON DELETE CASCADE,
    rating INTEGER CHECK(rating IN (1,2,3,4,5)),
    comment TEXT,
    submitted_by TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Analytics / stats cache
CREATE TABLE IF NOT EXISTS daily_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stat_date DATE NOT NULL UNIQUE,
    total_claims INTEGER DEFAULT 0,
    true_count INTEGER DEFAULT 0,
    false_count INTEGER DEFAULT 0,
    misleading_count INTEGER DEFAULT 0,
    unverified_count INTEGER DEFAULT 0,
    avg_processing_ms REAL,
    top_language TEXT,
    top_category TEXT
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_claims_status ON claims(status);
CREATE INDEX IF NOT EXISTS idx_claims_language ON claims(language_id);
CREATE INDEX IF NOT EXISTS idx_claims_created ON claims(created_at);
CREATE INDEX IF NOT EXISTS idx_verdicts_verdict ON verdicts(verdict);
CREATE INDEX IF NOT EXISTS idx_verdicts_confidence ON verdicts(confidence_score);

-- Seed languages
INSERT OR IGNORE INTO languages (code, name, script) VALUES
    ('hi', 'Hindi', 'Devanagari'),
    ('bn', 'Bengali', 'Bengali'),
    ('ta', 'Tamil', 'Tamil'),
    ('te', 'Telugu', 'Telugu'),
    ('mr', 'Marathi', 'Devanagari'),
    ('gu', 'Gujarati', 'Gujarati'),
    ('kn', 'Kannada', 'Kannada'),
    ('ml', 'Malayalam', 'Malayalam'),
    ('pa', 'Punjabi', 'Gurmukhi'),
    ('ur', 'Urdu', 'Nastaliq'),
    ('or', 'Odia', 'Odia'),
    ('as', 'Assamese', 'Bengali');

-- Seed categories
INSERT OR IGNORE INTO categories (name, icon, color) VALUES
    ('Politics', '🏛️', '#ef4444'),
    ('Health & Medicine', '🏥', '#10b981'),
    ('Science & Technology', '🔬', '#3b82f6'),
    ('Religion & Culture', '🕌', '#f59e0b'),
    ('Economy & Finance', '💰', '#8b5cf6'),
    ('Natural Disasters', '🌊', '#06b6d4'),
    ('Crime & Law', '⚖️', '#64748b'),
    ('Sports', '🏏', '#f97316'),
    ('International', '🌍', '#ec4899'),
    ('Entertainment', '🎬', '#84cc16');