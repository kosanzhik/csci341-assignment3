# CSCI 341 Assignment 3 - Executive Summary

**Research Conference and Paper Review Management System**

| Member | Student ID | Contribution |
|---|---|---|
| Sanzhar Koszhanov | `<STUDENT ID>` | 100% - individual submission: schema, seed data, Part 2 queries, web application, deployment, video |

## Completed work

- **Part 1 - Database.** PostgreSQL 16 schema of 15 tables based on the Appendix A reference schema, with all
  required primary keys, foreign keys, NOT NULL, UNIQUE and CHECK constraints, `ON DELETE CASCADE` from papers
  to versions, and the view `accepted_paper_schedule`. Seed data: 12 users, 3 conferences, 6 tracks, 5 sessions,
  14 papers, 19 versions, 19 completed reviews, covering every case listed in the assignment.
- **Part 2 - SQL through Python and SQLAlchemy.** `part2_queries.py` runs tasks 1-8 with parameterised SQL
  (`text()` + bound parameters), prints each statement and its result, shows before/after for updates and
  deletions, and rolls every mutation back so each task runs on the original seed data.
- **Part 3 - Web application.** Flask + SQLAlchemy administrative interface with full CRUD for users (author and
  reviewer profiles, labels, pools), papers (authors, keywords, versions), reviews and sessions. Every save is one
  transaction; failures are reported with the violated rule or constraint.
- **Required application checks.** (1) Self-reviews are rejected when a review is saved and when a paper's authors
  change. (2) Session assignments are validated on assignment and on changes of paper status, track, or session
  conference.
- **Optional rules enforced.** Coordinator and chair in the conference reviewer pool (composite foreign keys),
  one corresponding author per paper, every user has a role, authors and reviewers have at least one label,
  a paper has at least one author, keyword and version.
- **Deployment.** Render web service with a persistent Neon PostgreSQL database (links in `links.txt`).

## Incomplete or non-working requirements

- None known. Conferences, tracks, host institutions and research-area labels of tracks are read-only in the web
  interface, as permitted by the assignment.
- Design note: the implementation follows the Assignment 1 specification through the Appendix A reference
  schema, with no material changes. Design decisions are listed in the README.
