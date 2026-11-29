-- CSCI 341 Assignment 3 - Research Conference and Paper Review Management System
-- PostgreSQL schema. Re-runnable: drops everything and creates it again.

DROP VIEW  IF EXISTS accepted_paper_schedule;
DROP TABLE IF EXISTS review, paper_version, paper_author, paper_keyword, paper,
                     conference_session, track, conference_reviewer, conference_host,
                     conference, reviewer_expertise, reviewer, author_research_area,
                     author, app_user CASCADE;

-- ---------------------------------------------------------------- users
CREATE TABLE app_user (
    user_id      SERIAL PRIMARY KEY,
    given_name   VARCHAR(60)  NOT NULL,
    surname      VARCHAR(60)  NOT NULL,
    email        VARCHAR(120) NOT NULL,
    affiliation  VARCHAR(150) NOT NULL,
    country      VARCHAR(60)  NOT NULL,
    phone_number VARCHAR(20)  NOT NULL,
    CONSTRAINT uq_user_email UNIQUE (email)
);

CREATE TABLE author (
    author_id INTEGER PRIMARY KEY
        REFERENCES app_user (user_id) ON DELETE CASCADE,
    orcid     VARCHAR(19)                       -- optional
);

CREATE TABLE author_research_area (
    author_id  INTEGER     NOT NULL REFERENCES author (author_id) ON DELETE CASCADE,
    area_label VARCHAR(80) NOT NULL,
    PRIMARY KEY (author_id, area_label)
);

CREATE TABLE reviewer (
    reviewer_id      INTEGER PRIMARY KEY
        REFERENCES app_user (user_id) ON DELETE CASCADE,
    years_experience INTEGER NOT NULL,
    CONSTRAINT ck_reviewer_experience CHECK (years_experience >= 0)
);

CREATE TABLE reviewer_expertise (
    reviewer_id INTEGER     NOT NULL REFERENCES reviewer (reviewer_id) ON DELETE CASCADE,
    area_label  VARCHAR(80) NOT NULL,
    PRIMARY KEY (reviewer_id, area_label)
);

-- ---------------------------------------------------------------- conferences
CREATE TABLE conference (
    conference_id       SERIAL PRIMARY KEY,
    name                VARCHAR(200) NOT NULL,
    acronym             VARCHAR(20)  NOT NULL,
    description         TEXT         NOT NULL,
    city                VARCHAR(60)  NOT NULL,
    country             VARCHAR(60)  NOT NULL,
    start_date          DATE NOT NULL,
    end_date            DATE NOT NULL,
    submission_deadline DATE NOT NULL,
    review_deadline     DATE NOT NULL,
    CONSTRAINT ck_conference_dates CHECK (end_date >= start_date)
);

CREATE TABLE conference_host (
    conference_id INTEGER      NOT NULL REFERENCES conference (conference_id) ON DELETE CASCADE,
    host_name     VARCHAR(150) NOT NULL,
    PRIMARY KEY (conference_id, host_name)
);

-- Reviewer pool. Deleting a conference removes its pool rows only,
-- never the independent reviewer / user records.
CREATE TABLE conference_reviewer (
    conference_id INTEGER NOT NULL REFERENCES conference (conference_id) ON DELETE CASCADE,
    reviewer_id   INTEGER NOT NULL REFERENCES reviewer (reviewer_id)     ON DELETE CASCADE,
    PRIMARY KEY (conference_id, reviewer_id)
);

CREATE TABLE track (
    track_id       SERIAL PRIMARY KEY,
    conference_id  INTEGER      NOT NULL REFERENCES conference (conference_id) ON DELETE CASCADE,
    name           VARCHAR(120) NOT NULL,
    description    TEXT         NOT NULL,
    research_area  VARCHAR(80)  NOT NULL,
    coordinator_id INTEGER      NOT NULL REFERENCES reviewer (reviewer_id),
    -- optional rule, enforced: the coordinator belongs to the conference's reviewer pool
    CONSTRAINT fk_track_coordinator_in_pool
        FOREIGN KEY (conference_id, coordinator_id)
        REFERENCES conference_reviewer (conference_id, reviewer_id)
);

CREATE TABLE conference_session (
    session_id    SERIAL PRIMARY KEY,
    conference_id INTEGER      NOT NULL REFERENCES conference (conference_id) ON DELETE CASCADE,
    title         VARCHAR(150) NOT NULL,
    session_date  DATE         NOT NULL,
    start_time    TIME         NOT NULL,
    end_time      TIME         NOT NULL,
    room_label    VARCHAR(40)  NOT NULL,
    chair_id      INTEGER      NOT NULL REFERENCES reviewer (reviewer_id),
    CONSTRAINT ck_session_times CHECK (end_time > start_time),
    -- optional rule, enforced: the chair belongs to the conference's reviewer pool
    CONSTRAINT fk_session_chair_in_pool
        FOREIGN KEY (conference_id, chair_id)
        REFERENCES conference_reviewer (conference_id, reviewer_id)
);

-- ---------------------------------------------------------------- papers
CREATE TABLE paper (
    paper_id        SERIAL PRIMARY KEY,
    track_id        INTEGER      NOT NULL REFERENCES track (track_id),
    title           VARCHAR(250) NOT NULL,
    abstract        TEXT         NOT NULL,
    submission_date DATE         NOT NULL,
    status          VARCHAR(20)  NOT NULL DEFAULT 'submitted',
    -- NULL = not scheduled; one column => at most one session per paper
    session_id      INTEGER REFERENCES conference_session (session_id) ON DELETE SET NULL,
    CONSTRAINT ck_paper_status CHECK
        (status IN ('submitted', 'under review', 'accepted', 'rejected', 'withdrawn'))
);

CREATE TABLE paper_keyword (
    paper_id INTEGER     NOT NULL REFERENCES paper (paper_id) ON DELETE CASCADE,
    keyword  VARCHAR(80) NOT NULL,
    PRIMARY KEY (paper_id, keyword)
);

CREATE TABLE paper_author (
    paper_id         INTEGER NOT NULL REFERENCES paper (paper_id) ON DELETE CASCADE,
    author_id        INTEGER NOT NULL REFERENCES author (author_id),
    author_position  INTEGER NOT NULL,
    is_corresponding BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (paper_id, author_id),
    CONSTRAINT uq_paper_author_position UNIQUE (paper_id, author_position),
    CONSTRAINT ck_author_position CHECK (author_position > 0)
);

-- optional rule, enforced: at most one corresponding author per paper
CREATE UNIQUE INDEX uq_one_corresponding_author
    ON paper_author (paper_id) WHERE is_corresponding;

CREATE TABLE paper_version (
    paper_id      INTEGER      NOT NULL REFERENCES paper (paper_id) ON DELETE CASCADE,
    version_no    INTEGER      NOT NULL,
    file_location VARCHAR(300) NOT NULL,
    uploaded_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    change_note   TEXT,                              -- optional
    PRIMARY KEY (paper_id, version_no),
    CONSTRAINT ck_version_no CHECK (version_no > 0)
);

-- Completed reviews only: score, recommendation, comments and date are all NOT NULL.
CREATE TABLE review (
    review_id              SERIAL PRIMARY KEY,
    paper_id               INTEGER     NOT NULL REFERENCES paper (paper_id) ON DELETE CASCADE,
    reviewer_id            INTEGER     NOT NULL REFERENCES reviewer (reviewer_id),
    overall_score          INTEGER     NOT NULL,
    recommendation         VARCHAR(10) NOT NULL,
    comments_for_authors   TEXT        NOT NULL,
    confidential_comments  TEXT,                     -- optional
    review_submission_date DATE        NOT NULL,
    CONSTRAINT uq_review_paper_reviewer UNIQUE (paper_id, reviewer_id),
    CONSTRAINT ck_review_score CHECK (overall_score BETWEEN 1 AND 5),
    CONSTRAINT ck_review_recommendation CHECK (recommendation IN ('accept', 'reject'))
);

-- ---------------------------------------------------------------- view (Task 8)
CREATE VIEW accepted_paper_schedule AS
SELECT p.paper_id,
       p.title                              AS paper_title,
       c.conference_id,
       c.acronym,
       t.name                               AS track_name,
       s.session_id,
       s.title                              AS session_title,
       s.session_date,
       s.start_time,
       s.end_time,
       s.room_label,
       ch.given_name || ' ' || ch.surname   AS chair_name,
       au.given_name || ' ' || au.surname   AS corresponding_author,
       au.email                             AS corresponding_email
FROM paper p
JOIN conference_session s ON s.session_id = p.session_id
JOIN conference c         ON c.conference_id = s.conference_id
JOIN track t              ON t.track_id = p.track_id
JOIN app_user ch          ON ch.user_id = s.chair_id
JOIN paper_author pa      ON pa.paper_id = p.paper_id AND pa.is_corresponding
JOIN app_user au          ON au.user_id = pa.author_id;
