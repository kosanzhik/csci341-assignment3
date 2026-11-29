# CSCI 341 Assignment 3 - Research Conference and Paper Review Management System

Sanzhar Koszhanov - individual submission.

## 1. Software versions

| Software | Version |
|---|---|
| PostgreSQL | 16 |
| Python | 3.11+ (tested on 3.13) |
| SQLAlchemy | 2.1.9 |
| Flask | 3.1.3 |
| psycopg2-binary | 2.9.13 |
| gunicorn (deployment only) | 27.0.1 |

## 2. Files

| Path | Purpose |
|---|---|
| `sql/schema.sql` | Tables, constraints and the view (drops and re-creates everything) |
| `sql/seed.sql` | Sample data |
| `sql/database_export.sql` | Plain `pg_dump` export of schema + seed data + view |
| `db.py` | Engine, `create_schema`, `insert_seed_data`, `reset_database` |
| `part2_queries.py` | Part 2, tasks 1-8 |
| `part2_output.txt` | Output of one run of `part2_queries.py` |
| `app.py`, `templates/` | Part 3 Flask application |
| `requirements.txt`, `render.yaml` | Dependencies and deployment config |
| `executive_summary.md`, `links.txt` | Summary and URLs |

## 3. Setup and database restoration

```bash
createdb confdb                                   # once
python -m venv .venv && source .venv/bin/activate # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/confdb
#  Windows PowerShell:  $env:DATABASE_URL="postgresql://postgres:postgres@localhost:5432/confdb"
```

Three equivalent ways to create or restore the initial dataset:

1. `python db.py` - executes `sql/schema.sql` then `sql/seed.sql` through SQLAlchemy.
2. `psql -d confdb -f sql/database_export.sql` - restores the `pg_dump` export into an empty database.
3. In the web application: home page, button **Reset database to seed data**.

No foreign key is ever disabled; the scripts drop and re-create the tables.

## 4. Running

```bash
python part2_queries.py          # Part 2: creates the schema, seeds it, runs tasks 1-8
flask --app app run              # Part 3: http://127.0.0.1:5000
```

`part2_queries.py` runs tasks 1 and 2 for real (create + insert). Every update and delete (tasks 3 and 4) runs in
a transaction that prints before/after results and is then rolled back, so each task sees the original seed data.

## 5. Schema, keys and references

Primary keys are in **bold**; `FK ->` shows the referenced table. The design follows the Appendix A reference
schema.

| Table | Columns |
|---|---|
| `app_user` | **user_id**, given_name, surname, email (UNIQUE), affiliation, country, phone_number |
| `author` | **author_id** FK -> app_user, orcid (optional) |
| `author_research_area` | **author_id** FK -> author, **area_label** |
| `reviewer` | **reviewer_id** FK -> app_user, years_experience (CHECK >= 0) |
| `reviewer_expertise` | **reviewer_id** FK -> reviewer, **area_label** |
| `conference` | **conference_id**, name, acronym, description, city, country, start_date, end_date (CHECK end >= start), submission_deadline, review_deadline |
| `conference_host` | **conference_id** FK -> conference, **host_name** |
| `conference_reviewer` | **conference_id** FK -> conference, **reviewer_id** FK -> reviewer |
| `track` | **track_id**, conference_id FK -> conference, name, description, research_area, coordinator_id FK -> reviewer; (conference_id, coordinator_id) FK -> conference_reviewer |
| `conference_session` | **session_id**, conference_id FK -> conference, title, session_date, start_time, end_time (CHECK end > start), room_label, chair_id FK -> reviewer; (conference_id, chair_id) FK -> conference_reviewer |
| `paper` | **paper_id**, track_id FK -> track, title, abstract, submission_date, status (CHECK 5 values), session_id FK -> conference_session (optional, NULL = not scheduled) |
| `paper_keyword` | **paper_id** FK -> paper, **keyword** |
| `paper_author` | **paper_id** FK -> paper, **author_id** FK -> author, author_position (CHECK > 0, UNIQUE per paper), is_corresponding |
| `paper_version` | **paper_id** FK -> paper, **version_no** (CHECK > 0), file_location, uploaded_at, change_note (optional) |
| `review` | **review_id**, paper_id FK -> paper, reviewer_id FK -> reviewer, overall_score (CHECK 1-5), recommendation (CHECK accept/reject), comments_for_authors, confidential_comments (optional), review_submission_date; UNIQUE (paper_id, reviewer_id) |
| `accepted_paper_schedule` | View, one row per paper assigned to a session |

All columns are NOT NULL except the three marked optional and `paper.session_id`. Multivalued attributes (research
areas, expertise, hosts, keywords, authors) are separate relations; nothing is stored comma-separated.

### Deletion actions

| Deleting | Effect |
|---|---|
| paper | CASCADE to paper_version (required), paper_author, paper_keyword, review |
| conference_session | `paper.session_id` SET NULL (papers become unscheduled) |
| conference | CASCADE to hosts, pool rows, tracks, sessions; users and reviewers are kept. Rejected while a track still has papers |
| app_user | CASCADE to author/reviewer profile, labels and pool rows. Rejected (RESTRICT) if the user has authorships or reviews, coordinates a track, or chairs a session |
| track | Rejected while it has papers |

## 6. Required checks

**Database constraints** (all in `sql/schema.sql`): unique emails `uq_user_email`; unique author position per paper
`uq_paper_author_position`; one review per reviewer and paper `uq_review_paper_reviewer`; `ck_paper_status`,
`ck_review_score`, `ck_review_recommendation`, `ck_author_position`, `ck_version_no`, `ck_reviewer_experience`,
`ck_conference_dates`, `ck_session_times`. Reviews are completed reviews only: score, recommendation, comments and
date are NOT NULL.

**Application checks** (in `app.py`, plain validation inside the saving transaction):

1. *No self-reviews.* `check_no_self_review` runs when a review is created or edited;
   `check_authors_not_reviewers` runs when a paper's authors are changed.
2. *Valid session assignment.* `check_session_assignment` runs on every paper save, so it covers assigning a
   session and changing status or track of a scheduled paper. `save_session` rejects moving a session to another
   conference while it holds papers of the old one. Invalid changes are rejected (nothing is silently removed).
   Tracks and conferences are read-only in the application, so a track cannot change conference there.

## 7. Other business rules (from Assignment 1)

All of these hold in the seed data.

| Assignment 1 rule | Enforced automatically? |
|---|---|
| Track coordinator and session chair belong to the conference's reviewer pool | Yes - composite foreign keys, plus a form check for chairs |
| Exactly one corresponding author per paper | Yes - partial unique index `uq_one_corresponding_author` (at most one) + application (exactly one) |
| Every paper has at least one author | Yes - application (paper form) |
| Every paper has at least one keyword | Yes - application (paper form) |
| Every paper has at least one version | Yes - application (first version is created with the paper; the last version cannot be deleted) |
| Every user is an author, a reviewer, or both | Yes - application (user form) |
| An author has at least one research-area label | Yes - application (user form) |
| A reviewer has at least one expertise-area label | Yes - application (user form) |
| Removing a conference does not remove its reviewers | Yes - only `conference_reviewer` rows cascade |
| Every conference has at least one host institution, one track and one pool reviewer | No - holds in seed data (these tables are read-only in the application) |

## 8. Design assumptions

- The relational design is the Appendix A reference schema, which maps the Assignment 1 specification;
  Assignment 1 diagrams are not resubmitted. There are no material changes from Assignment 1.
- `status` values are stored in lower case exactly as listed in the assignment.
- Version numbers may have gaps; the highest number is the current version (paper 2 has versions 1 and 3).
- Authentication and file upload are out of scope; `file_location` stores a path string.
- The seed script uses explicit ids so that documented parameters are stable, then advances the sequences.
- Session 5 (Tashkent) is intentionally empty to show that task 4.2 only deletes Astana sessions; paper 12 is
  withdrawn with Amina as a non-corresponding co-author to show that task 4.1 keeps it.

## 9. Query parameter values (Part 2)

| Task | Parameter | Value |
|---|---|---|
| 3.1 | email, phone | `arman.armanov@example.com`, `+77773414141` |
| 3.2 | city | `Astana` (+7 days), every other city +3 days |
| 4.1 | email | `amina.aminova@example.com` (deletes papers 8 and 9) |
| 4.2 | city | `Astana` (deletes session 3) |
| 5.1 | status | `accepted` |
| 5.2 | phrase | `machine learning` (matches papers 3, 4, 6) |
| 5.3 | paper_id | `1` (versions 3, 2, 1) |
| 5.4 | conference_id, area, min_years | `1`, `Databases`, `3` |
| 6.1 - 8 | none | - |

## 10. Deployment (Render + Neon, both free)

1. Push this folder to a GitHub repository.
2. Create a project at neon.com and copy its connection string (`postgresql://...?sslmode=require`).
3. On render.com: New -> Web Service -> pick the repository. Build command `pip install -r requirements.txt`,
   start command `gunicorn app:app`, instance type Free.
4. Add environment variables `DATABASE_URL` (the Neon string) and `SECRET_KEY` (any random text).
5. Open the service URL. On first start the application creates the schema and loads the seed data.
6. To run Part 2 against the deployed database, set the same `DATABASE_URL` locally and run
   `python part2_queries.py`.

## 11. Demo data worth knowing (Part 3)

- Self-review: Dana Serikova is a reviewer and a co-author of paper 6; a review by Dana for paper 6 is rejected.
- Invalid session: paper 7 is `submitted`, so it cannot be scheduled; paper 4 is accepted in AICDS 2026, so it
  cannot go into session 4 of CASLS 2027.
