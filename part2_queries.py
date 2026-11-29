"""CSCI 341 Assignment 3 - Part 2: SQL operations through Python and SQLAlchemy.

Run:  python part2_queries.py            (prints everything)
      python part2_queries.py > part2_output.txt

Every statement is parameterised SQL executed with sqlalchemy.text() and bound
parameters. All filtering, joins and aggregation happen inside PostgreSQL.
Updates and deletions run inside a transaction that is rolled back, so every
task sees the original seed dataset.
"""
import textwrap

from sqlalchemy import text

from db import create_schema, get_engine, insert_seed_data

# ---- documented query parameter values --------------------------------------
ARMAN_EMAIL = "arman.armanov@example.com"
ARMAN_NEW_PHONE = "+77773414141"
AMINA_EMAIL = "amina.aminova@example.com"
CITY = "Astana"
PHRASE = "machine learning"
SELECTED_PAPER_ID = 1          # task 5.3 (paper with three versions)
SELECTED_CONFERENCE_ID = 1     # task 5.4 (AICDS 2026, Astana)
EXPERTISE = "Databases"
MIN_YEARS = 3

TABLES = [
    "app_user", "author", "author_research_area", "reviewer", "reviewer_expertise",
    "conference", "conference_host", "conference_reviewer", "track",
    "conference_session", "paper", "paper_keyword", "paper_author",
    "paper_version", "review",
]

engine = get_engine()


# ---- output helpers ----------------------------------------------------------
def heading(title):
    print("\n" + "=" * 100)
    print(title)
    print("=" * 100)


def show_sql(sql, params=None):
    print("SQL:")
    for line in textwrap.dedent(sql).strip().splitlines():
        print("    " + line)
    if params:
        print("Bound parameters:", params)


def print_rows(result, label="Result"):
    cols = list(result.keys())
    rows = [["NULL" if v is None else str(v) for v in row] for row in result.fetchall()]
    widths = [max(len(c), *(len(r[i]) for r in rows)) if rows else len(c)
              for i, c in enumerate(cols)]
    print(f"{label}:")
    print("    " + " | ".join(c.ljust(w) for c, w in zip(cols, widths)))
    print("    " + "-+-".join("-" * w for w in widths))
    for r in rows:
        print("    " + " | ".join(v.ljust(w) for v, w in zip(r, widths)))
    print(f"    ({len(rows)} row{'s' if len(rows) != 1 else ''})")


def query(conn, sql, params=None, label="Result"):
    print_rows(conn.execute(text(sql), params or {}), label)


def run_select(title, sql, params=None):
    heading(title)
    show_sql(sql, params)
    with engine.connect() as conn:
        query(conn, sql, params)


# ==============================================================================
# 1  CREATE statements
# ==============================================================================
def task_1():
    heading("TASK 1 - CREATE statements (executes sql/schema.sql through SQLAlchemy)")
    create_schema(engine)
    print("Executed sql/schema.sql: all tables, constraints and the view were created.")
    with engine.connect() as conn:
        query(conn, """
            SELECT table_name, table_type
            FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_type, table_name""", label="Objects created")
        query(conn, """
            SELECT tc.table_name, tc.constraint_type, COUNT(*) AS how_many
            FROM information_schema.table_constraints tc
            WHERE tc.table_schema = 'public'
              AND tc.constraint_type IN ('PRIMARY KEY', 'FOREIGN KEY', 'UNIQUE')
            GROUP BY tc.table_name, tc.constraint_type
            ORDER BY tc.table_name, tc.constraint_type""", label="Key constraints per table")
        query(conn, """
            SELECT conrelid::regclass AS table_name, conname, pg_get_constraintdef(oid) AS definition
            FROM pg_constraint
            WHERE contype = 'c' AND connamespace = 'public'::regnamespace
            ORDER BY 1, 2""", label="CHECK constraints")


# ==============================================================================
# 2  INSERT statements
# ==============================================================================
def task_2():
    heading("TASK 2 - INSERT statements (executes sql/seed.sql through SQLAlchemy)")
    insert_seed_data(engine)
    print("Executed sql/seed.sql. Restore this dataset at any time with:  python db.py")
    counts_sql = "\nUNION ALL ".join(
        f"SELECT {i} AS ord, '{t}' AS table_name, COUNT(*) AS row_count FROM {t}"
        for i, t in enumerate(TABLES))
    sql = f"SELECT table_name, row_count FROM (\n{counts_sql}\n) c ORDER BY ord"
    with engine.connect() as conn:
        query(conn, sql, label="Row count of every table")


# ==============================================================================
# 3  UPDATE statements
# ==============================================================================
def task_3_1():
    heading("TASK 3.1 - Update Arman Armanov's phone number (identified by email)")
    check = "SELECT user_id, given_name, surname, email, phone_number FROM app_user WHERE email = :email"
    sql = """
        UPDATE app_user
        SET phone_number = :phone
        WHERE email = :email"""
    params = {"phone": ARMAN_NEW_PHONE, "email": ARMAN_EMAIL}
    show_sql(sql, params)
    with engine.connect() as conn:
        trans = conn.begin()
        query(conn, check, {"email": ARMAN_EMAIL}, "Before")
        result = conn.execute(text(sql), params)
        print(f"Rows updated: {result.rowcount}")
        query(conn, check, {"email": ARMAN_EMAIL}, "After")
        trans.rollback()
        print("Transaction rolled back - seed data restored.")


def task_3_2():
    heading("TASK 3.2 - Extend review deadlines: +7 days in Astana, +3 days elsewhere (one UPDATE)")
    check = "SELECT conference_id, acronym, city, review_deadline FROM conference ORDER BY conference_id"
    sql = """
        UPDATE conference
        SET review_deadline = review_deadline
                              + CASE WHEN city = :city THEN 7 ELSE 3 END"""
    params = {"city": CITY}
    show_sql(sql, params)
    print("(PostgreSQL date arithmetic: DATE + INTEGER adds that many days.)")
    with engine.connect() as conn:
        trans = conn.begin()
        query(conn, check, label="Before")
        result = conn.execute(text(sql), params)
        print(f"Rows updated: {result.rowcount}")
        query(conn, check, label="After")
        trans.rollback()
        print("Transaction rolled back - seed data restored.")


# ==============================================================================
# 4  DELETE statements
# ==============================================================================
def task_4_1():
    heading("TASK 4.1 - Delete withdrawn papers whose corresponding author is Amina Aminova")
    papers = """
        SELECT p.paper_id, p.title, p.status,
               u.email AS corresponding_email,
               (SELECT COUNT(*) FROM paper_author  x WHERE x.paper_id = p.paper_id) AS authorships,
               (SELECT COUNT(*) FROM paper_keyword x WHERE x.paper_id = p.paper_id) AS keywords,
               (SELECT COUNT(*) FROM paper_version x WHERE x.paper_id = p.paper_id) AS versions,
               (SELECT COUNT(*) FROM review        x WHERE x.paper_id = p.paper_id) AS reviews
        FROM paper p
        JOIN paper_author pa ON pa.paper_id = p.paper_id AND pa.is_corresponding
        JOIN app_user u      ON u.user_id = pa.author_id
        WHERE p.status = 'withdrawn'
        ORDER BY p.paper_id"""
    totals = """
        SELECT (SELECT COUNT(*) FROM paper)         AS papers,
               (SELECT COUNT(*) FROM paper_author)  AS authorships,
               (SELECT COUNT(*) FROM paper_keyword) AS keywords,
               (SELECT COUNT(*) FROM paper_version) AS versions,
               (SELECT COUNT(*) FROM review)        AS reviews,
               (SELECT COUNT(*) FROM app_user)      AS users,
               (SELECT COUNT(*) FROM track)         AS tracks,
               (SELECT COUNT(*) FROM conference)    AS conferences"""
    sql = """
        DELETE FROM paper p
        USING paper_author pa
        JOIN app_user u ON u.user_id = pa.author_id
        WHERE pa.paper_id = p.paper_id
          AND pa.is_corresponding
          AND u.email = :email
          AND p.status = 'withdrawn'
        RETURNING p.paper_id, p.title"""
    params = {"email": AMINA_EMAIL}
    show_sql(sql, params)
    print("(ON DELETE CASCADE on paper_author, paper_keyword, paper_version and review\n"
          " removes the dependent rows inside the same statement and transaction.)")
    with engine.connect() as conn:
        trans = conn.begin()
        query(conn, papers, label="Before - all withdrawn papers with their dependent row counts")
        query(conn, totals, label="Before - table totals")
        print_rows(conn.execute(text(sql), params), "Deleted papers (RETURNING)")
        query(conn, papers, label="After - withdrawn papers (paper 12 stays: Amina is only a co-author)")
        query(conn, totals, label="After - table totals (users, tracks, conferences unchanged)")
        trans.rollback()
        print("Transaction rolled back - seed data restored.")


def task_4_2():
    heading("TASK 4.2 - Delete empty sessions of conferences held in Astana")
    check = """
        SELECT s.session_id, s.title, c.acronym, c.city,
               (SELECT COUNT(*) FROM paper p WHERE p.session_id = s.session_id) AS papers_assigned
        FROM conference_session s
        JOIN conference c ON c.conference_id = s.conference_id
        ORDER BY s.session_id"""
    sql = """
        DELETE FROM conference_session s
        WHERE s.conference_id IN (SELECT c.conference_id FROM conference c WHERE c.city = :city)
          AND NOT EXISTS (SELECT 1 FROM paper p WHERE p.session_id = s.session_id)
        RETURNING s.session_id, s.title"""
    params = {"city": CITY}
    show_sql(sql, params)
    with engine.connect() as conn:
        trans = conn.begin()
        query(conn, check, label="Before")
        print_rows(conn.execute(text(sql), params), "Deleted sessions (RETURNING)")
        query(conn, check, label="After (session 5 is empty but in Tashkent, so it stays)")
        query(conn, "SELECT COUNT(*) AS conferences FROM conference", label="Conferences kept")
        trans.rollback()
        print("Transaction rolled back - seed data restored.")


# ==============================================================================
# 5  Simple queries
# ==============================================================================
def task_5():
    run_select("TASK 5.1 - Accepted papers with corresponding author, track and conference", """
        SELECT p.paper_id, p.title,
               u.given_name || ' ' || u.surname AS corresponding_author,
               u.email, t.name AS track_name, c.conference_id, c.acronym
        FROM paper p
        JOIN paper_author pa ON pa.paper_id = p.paper_id AND pa.is_corresponding
        JOIN app_user u      ON u.user_id = pa.author_id
        JOIN track t         ON t.track_id = p.track_id
        JOIN conference c    ON c.conference_id = t.conference_id
        WHERE p.status = :status
        ORDER BY p.paper_id""", {"status": "accepted"})

    run_select("TASK 5.2 - Papers whose abstract contains 'machine learning' (case-insensitive)", """
        SELECT paper_id, title
        FROM paper
        WHERE abstract ILIKE '%' || :phrase || '%'
        ORDER BY paper_id""", {"phrase": PHRASE})

    run_select("TASK 5.3 - All versions of a selected paper, newest version first", """
        SELECT version_no, file_location, uploaded_at
        FROM paper_version
        WHERE paper_id = :paper_id
        ORDER BY version_no DESC""", {"paper_id": SELECTED_PAPER_ID})

    run_select("TASK 5.4 - Pool reviewers of a conference with Databases expertise and >= 3 years", """
        SELECT r.reviewer_id, u.given_name || ' ' || u.surname AS full_name, u.email
        FROM conference_reviewer cr
        JOIN reviewer r ON r.reviewer_id = cr.reviewer_id
        JOIN app_user u ON u.user_id = r.reviewer_id
        WHERE cr.conference_id = :conference_id
          AND r.years_experience >= :min_years
          AND EXISTS (SELECT 1 FROM reviewer_expertise e
                      WHERE e.reviewer_id = r.reviewer_id AND e.area_label = :area)
        ORDER BY r.reviewer_id""",
               {"conference_id": SELECTED_CONFERENCE_ID, "min_years": MIN_YEARS, "area": EXPERTISE})


# ==============================================================================
# 6  Complex queries
# ==============================================================================
def task_6():
    run_select("TASK 6.1 - Per track: distinct papers and distinct authors (empty tracks = 0)", """
        SELECT t.track_id, t.name, t.conference_id,
               COUNT(DISTINCT p.paper_id)   AS paper_count,
               COUNT(DISTINCT pa.author_id) AS author_count
        FROM track t
        LEFT JOIN paper p         ON p.track_id = t.track_id
        LEFT JOIN paper_author pa ON pa.paper_id = p.paper_id
        GROUP BY t.track_id, t.name, t.conference_id
        ORDER BY t.track_id""")

    run_select("TASK 6.2 - Per reviewer: completed reviews and average score (0 and NULL if none)", """
        SELECT r.reviewer_id, u.given_name || ' ' || u.surname AS full_name,
               COUNT(rv.review_id)             AS review_count,
               ROUND(AVG(rv.overall_score), 2) AS avg_score
        FROM reviewer r
        JOIN app_user u     ON u.user_id = r.reviewer_id
        LEFT JOIN review rv ON rv.reviewer_id = r.reviewer_id
        GROUP BY r.reviewer_id, u.given_name, u.surname
        ORDER BY r.reviewer_id""")

    run_select("TASK 6.3 - Per conference: papers, accepted papers, average review score", """
        SELECT c.conference_id, c.acronym,
               COUNT(DISTINCT p.paper_id)                                       AS total_papers,
               COUNT(DISTINCT p.paper_id) FILTER (WHERE p.status = 'accepted')  AS accepted_papers,
               ROUND(AVG(rv.overall_score), 2)                                  AS avg_score
        FROM conference c
        LEFT JOIN track t   ON t.conference_id = c.conference_id
        LEFT JOIN paper p   ON p.track_id = t.track_id
        LEFT JOIN review rv ON rv.paper_id = p.paper_id
        GROUP BY c.conference_id, c.acronym
        ORDER BY c.conference_id""")
    print("(The join chain conference -> track -> paper -> review yields exactly one row per review,\n"
          " so AVG counts each review once; COUNT(DISTINCT paper_id) stops multi-review papers\n"
          " from inflating the paper counts.)")

    run_select("TASK 6.4 - Reviewers with more reviews than the average per reviewer (CTE)", """
        WITH review_counts AS (
            SELECT r.reviewer_id, COUNT(rv.review_id) AS review_count
            FROM reviewer r
            LEFT JOIN review rv ON rv.reviewer_id = r.reviewer_id
            GROUP BY r.reviewer_id
        ),
        overall AS (
            SELECT AVG(review_count) AS avg_reviews FROM review_counts
        )
        SELECT rc.reviewer_id, u.given_name || ' ' || u.surname AS full_name,
               rc.review_count, ROUND(o.avg_reviews, 2) AS avg_reviews_per_reviewer
        FROM review_counts rc
        CROSS JOIN overall o
        JOIN app_user u ON u.user_id = rc.reviewer_id
        WHERE rc.review_count > o.avg_reviews
        ORDER BY rc.review_count DESC, rc.reviewer_id""")


# ==============================================================================
# 7  Derived attribute
# ==============================================================================
def task_7():
    run_select("TASK 7 - Acceptance rate per conference (derived attribute)", """
        SELECT c.conference_id, c.acronym,
               COUNT(p.paper_id) FILTER (WHERE p.status = 'accepted') AS accepted_count,
               COUNT(p.paper_id) FILTER (WHERE p.status = 'rejected') AS rejected_count,
               ROUND(100.0 * COUNT(p.paper_id) FILTER (WHERE p.status = 'accepted')
                     / NULLIF(COUNT(p.paper_id) FILTER (WHERE p.status IN ('accepted', 'rejected')), 0),
                     2) AS acceptance_rate
        FROM conference c
        LEFT JOIN track t ON t.conference_id = c.conference_id
        LEFT JOIN paper p ON p.track_id = t.track_id
        GROUP BY c.conference_id, c.acronym
        ORDER BY c.conference_id""")


# ==============================================================================
# 8  View
# ==============================================================================
def task_8():
    heading("TASK 8 - View accepted_paper_schedule")
    create_view = """
        CREATE OR REPLACE VIEW accepted_paper_schedule AS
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
        JOIN app_user au          ON au.user_id = pa.author_id"""
    select_view = """
        SELECT *
        FROM accepted_paper_schedule
        ORDER BY conference_id, session_date, start_time, session_id, paper_id"""
    show_sql(create_view)
    with engine.begin() as conn:
        conn.execute(text(create_view))
    print("View created (it is a stored query, not a copied table).\n")
    show_sql(select_view)
    with engine.connect() as conn:
        query(conn, "SELECT table_name, table_type FROM information_schema.tables "
                    "WHERE table_name = 'accepted_paper_schedule'", label="Catalog check")
        query(conn, select_view)
    print("(Paper 4 is accepted but has no session, so it does not appear.)")


if __name__ == "__main__":
    task_1()
    task_2()
    task_3_1()
    task_3_2()
    task_4_1()
    task_4_2()
    task_5()
    task_6()
    task_7()
    task_8()
    print("\nAll tasks finished. The database holds the original seed dataset.")
