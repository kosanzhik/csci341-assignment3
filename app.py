"""CSCI 341 Assignment 3 - Part 3: Flask administrative web application.

CRUD for users (with author / reviewer profiles), papers (with authors, keywords,
versions), reviews and sessions. Conferences, tracks, hosts and reviewer pools come
from the seed script and are shown read-only / used as selection lists.

Run locally:  flask --app app run        (or: python app.py)
"""
import os
from datetime import date

from flask import Flask, flash, redirect, render_template, request, url_for
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from db import get_engine, reset_database

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "csci341-dev-key")
engine = get_engine()

STATUSES = ["submitted", "under review", "accepted", "rejected", "withdrawn"]
RECOMMENDATIONS = ["accept", "reject"]
AUTHOR_ROWS = 5          # author slots shown on the paper form


class ValidationError(Exception):
    """An application-level check failed; the whole transaction is rolled back."""


# Database constraint name -> message shown to the user.
CONSTRAINT_MESSAGES = {
    "uq_user_email": "This email is already used by another user (emails are unique).",
    "uq_paper_author_position": "Two authors of one paper cannot share the same position.",
    "paper_author_pkey": "The same author is listed twice on this paper.",
    "uq_one_corresponding_author": "A paper can have only one corresponding author.",
    "uq_review_paper_reviewer": "This reviewer has already reviewed this paper "
                                "(at most one review per reviewer and paper).",
    "ck_review_score": "Overall score must be an integer from 1 to 5.",
    "ck_review_recommendation": "Recommendation must be 'accept' or 'reject'.",
    "ck_paper_status": "Status must be submitted, under review, accepted, rejected or withdrawn.",
    "ck_author_position": "Author position must be a positive integer.",
    "ck_version_no": "Version number must be a positive integer.",
    "ck_reviewer_experience": "Years of reviewing experience cannot be negative.",
    "ck_session_times": "Session end time must be later than its start time.",
    "paper_version_pkey": "This paper already has a version with that number.",
    "fk_session_chair_in_pool": "The chair must belong to the reviewer pool of the session's "
                                "conference (or: this reviewer chairs a session of that conference "
                                "and cannot leave its pool).",
    "fk_track_coordinator_in_pool": "This reviewer coordinates a track of that conference and "
                                    "cannot leave its reviewer pool.",
    "paper_author_author_id_fkey": "This user is an author of at least one paper, so the author "
                                   "profile / user cannot be removed. Remove the authorships first.",
    "review_reviewer_id_fkey": "This user has written reviews, so the reviewer profile / user "
                               "cannot be removed. Delete those reviews first.",
    "track_coordinator_id_fkey": "This user coordinates a track and cannot be removed.",
    "conference_session_chair_id_fkey": "This user chairs a session and cannot be removed. "
                                        "Change the session chair first.",
}


def db_error_message(exc: DBAPIError) -> str:
    diag = getattr(exc.orig, "diag", None)
    name = getattr(diag, "constraint_name", None)
    if name in CONSTRAINT_MESSAGES:
        return f"{CONSTRAINT_MESSAGES[name]} [database constraint: {name}]"
    primary = getattr(diag, "message_primary", None) or str(exc.orig).splitlines()[0]
    return f"Database rejected the operation: {primary}"


def run_tx(work, success):
    """Run work(conn) in ONE transaction. Returns its result, or None after a rollback."""
    try:
        with engine.begin() as conn:
            result = work(conn)
        flash(success(result) if callable(success) else success, "ok")
        return result if result is not None else True
    except ValidationError as exc:
        flash(f"Rejected: {exc}", "error")
    except (IntegrityError, DBAPIError) as exc:
        flash(db_error_message(exc), "error")
    return None


def q(conn, sql, **params):
    return conn.execute(text(sql), params).mappings().all()


def q1(conn, sql, **params):
    return conn.execute(text(sql), params).mappings().first()


def lines(value):
    """Split a textarea into distinct non-empty labels (one per line)."""
    seen, out = set(), []
    for raw in (value or "").replace(",", "\n").splitlines():
        item = raw.strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def to_int(value, field):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a whole number.")


def required(form, *fields):
    for f in fields:
        if not (form.get(f) or "").strip():
            raise ValidationError(f"'{f.replace('_', ' ')}' is required.")


# ----------------------------------------------------------------------------
# The two required application checks
# ----------------------------------------------------------------------------
def check_no_self_review(conn, paper_id, reviewer_id):
    """Check 1 (on saving a review): a reviewer cannot review a paper they authored."""
    hit = q1(conn, """
        SELECT u.given_name || ' ' || u.surname AS name, p.title
        FROM paper_author pa
        JOIN app_user u ON u.user_id = pa.author_id
        JOIN paper p    ON p.paper_id = pa.paper_id
        WHERE pa.paper_id = :pid AND pa.author_id = :rid""", pid=paper_id, rid=reviewer_id)
    if hit:
        raise ValidationError(f"self-review - {hit['name']} is an author of "
                              f"paper #{paper_id} \"{hit['title']}\" and cannot review it.")


def check_authors_not_reviewers(conn, paper_id, author_ids):
    """Check 1 (on changing a paper's authors): no author may already be its reviewer."""
    if not author_ids:
        return
    hit = q1(conn, """
        SELECT u.given_name || ' ' || u.surname AS name
        FROM review r JOIN app_user u ON u.user_id = r.reviewer_id
        WHERE r.paper_id = :pid AND r.reviewer_id = ANY(:ids)""", pid=paper_id, ids=list(author_ids))
    if hit:
        raise ValidationError(f"self-review - {hit['name']} has already reviewed paper "
                              f"#{paper_id} and therefore cannot be added as its author.")


def check_session_assignment(conn, status, track_id, session_id):
    """Check 2: a scheduled paper must be accepted and its track and session must
    belong to the same conference."""
    if session_id is None:
        return
    if status != "accepted":
        raise ValidationError("invalid session assignment - only accepted papers can be "
                              f"scheduled in a session (this paper's status is '{status}').")
    row = q1(conn, """
        SELECT t.conference_id AS track_conf, s.conference_id AS session_conf,
               tc.acronym AS track_acr, sc.acronym AS session_acr
        FROM track t
        JOIN conference tc ON tc.conference_id = t.conference_id
        CROSS JOIN conference_session s
        JOIN conference sc ON sc.conference_id = s.conference_id
        WHERE t.track_id = :tid AND s.session_id = :sid""", tid=track_id, sid=session_id)
    if row is None:
        raise ValidationError("the selected track or session does not exist.")
    if row["track_conf"] != row["session_conf"]:
        raise ValidationError("invalid session assignment - the paper's track belongs to "
                              f"{row['track_acr']} but the session belongs to {row['session_acr']}.")


# ----------------------------------------------------------------------------
# Home, reference data, reset
# ----------------------------------------------------------------------------
@app.route("/")
def index():
    with engine.connect() as conn:
        counts = q1(conn, """
            SELECT (SELECT COUNT(*) FROM app_user)           AS users,
                   (SELECT COUNT(*) FROM paper)              AS papers,
                   (SELECT COUNT(*) FROM review)             AS reviews,
                   (SELECT COUNT(*) FROM conference_session) AS sessions,
                   (SELECT COUNT(*) FROM conference)         AS conferences,
                   (SELECT COUNT(*) FROM track)              AS tracks""")
    return render_template("index.html", counts=counts)


@app.route("/reference")
def reference():
    with engine.connect() as conn:
        conferences = q(conn, """
            SELECT c.*,
                   (SELECT string_agg(h.host_name, ', ' ORDER BY h.host_name)
                      FROM conference_host h WHERE h.conference_id = c.conference_id) AS hosts,
                   (SELECT string_agg(u.given_name || ' ' || u.surname, ', ' ORDER BY u.surname)
                      FROM conference_reviewer cr JOIN app_user u ON u.user_id = cr.reviewer_id
                     WHERE cr.conference_id = c.conference_id) AS pool
            FROM conference c ORDER BY c.conference_id""")
        tracks = q(conn, """
            SELECT t.track_id, t.name, t.research_area, c.acronym,
                   u.given_name || ' ' || u.surname AS coordinator,
                   (SELECT COUNT(*) FROM paper p WHERE p.track_id = t.track_id) AS papers
            FROM track t
            JOIN conference c ON c.conference_id = t.conference_id
            JOIN app_user u   ON u.user_id = t.coordinator_id
            ORDER BY t.track_id""")
        schedule = q(conn, """
            SELECT * FROM accepted_paper_schedule
            ORDER BY conference_id, session_date, start_time, session_id, paper_id""")
    return render_template("reference.html", conferences=conferences, tracks=tracks,
                           schedule=schedule)


@app.post("/reset")
def reset():
    reset_database(engine)
    flash("Database re-created and the original seed dataset restored.", "ok")
    return redirect(url_for("index"))


# ----------------------------------------------------------------------------
# Users (with author and reviewer profiles)
# ----------------------------------------------------------------------------
@app.route("/users")
def users():
    with engine.connect() as conn:
        data = q(conn, """
            SELECT u.*, a.author_id IS NOT NULL AS is_author, a.orcid,
                   r.reviewer_id IS NOT NULL AS is_reviewer, r.years_experience,
                   (SELECT string_agg(area_label, ', ' ORDER BY area_label)
                      FROM author_research_area x WHERE x.author_id = u.user_id) AS areas,
                   (SELECT string_agg(area_label, ', ' ORDER BY area_label)
                      FROM reviewer_expertise x WHERE x.reviewer_id = u.user_id) AS expertise
            FROM app_user u
            LEFT JOIN author a   ON a.author_id = u.user_id
            LEFT JOIN reviewer r ON r.reviewer_id = u.user_id
            ORDER BY u.user_id""")
    return render_template("users.html", users=data)


def load_user_form(conn, user_id):
    u = q1(conn, """
        SELECT u.*, a.author_id IS NOT NULL AS is_author, a.orcid,
               r.reviewer_id IS NOT NULL AS is_reviewer, r.years_experience
        FROM app_user u
        LEFT JOIN author a   ON a.author_id = u.user_id
        LEFT JOIN reviewer r ON r.reviewer_id = u.user_id
        WHERE u.user_id = :id""", id=user_id)
    if u is None:
        return None
    form = dict(u)
    form["areas"] = "\n".join(r["area_label"] for r in q(
        conn, "SELECT area_label FROM author_research_area WHERE author_id = :id ORDER BY 1", id=user_id))
    form["expertise"] = "\n".join(r["area_label"] for r in q(
        conn, "SELECT area_label FROM reviewer_expertise WHERE reviewer_id = :id ORDER BY 1", id=user_id))
    form["pools"] = [r["conference_id"] for r in q(
        conn, "SELECT conference_id FROM conference_reviewer WHERE reviewer_id = :id", id=user_id)]
    return form


def user_form_from_request():
    f = request.form
    form = {k: f.get(k, "").strip() for k in
            ("given_name", "surname", "email", "affiliation", "country", "phone_number",
             "orcid", "years_experience", "areas", "expertise")}
    form["is_author"] = "is_author" in f
    form["is_reviewer"] = "is_reviewer" in f
    form["pools"] = [int(x) for x in f.getlist("pools")]
    return form


def save_user(conn, user_id, form):
    required(form, "given_name", "surname", "email", "affiliation", "country", "phone_number")
    # optional business rule, enforced: every user is an author, a reviewer, or both
    if not (form["is_author"] or form["is_reviewer"]):
        raise ValidationError("every user must have the author role, the reviewer role, or both.")
    base = {k: form[k] for k in ("given_name", "surname", "email", "affiliation", "country", "phone_number")}
    if user_id is None:
        user_id = conn.execute(text("""
            INSERT INTO app_user (given_name, surname, email, affiliation, country, phone_number)
            VALUES (:given_name, :surname, :email, :affiliation, :country, :phone_number)
            RETURNING user_id"""), base).scalar_one()
    else:
        conn.execute(text("""
            UPDATE app_user SET given_name = :given_name, surname = :surname, email = :email,
                   affiliation = :affiliation, country = :country, phone_number = :phone_number
            WHERE user_id = :id"""), {**base, "id": user_id})

    # ---- author profile + research areas (multivalued attribute)
    if form["is_author"]:
        conn.execute(text("""
            INSERT INTO author (author_id, orcid) VALUES (:id, :orcid)
            ON CONFLICT (author_id) DO UPDATE SET orcid = EXCLUDED.orcid"""),
                     {"id": user_id, "orcid": form["orcid"] or None})
        conn.execute(text("DELETE FROM author_research_area WHERE author_id = :id"), {"id": user_id})
        if not lines(form["areas"]):       # Assignment 1 rule, enforced
            raise ValidationError("an author needs at least one research-area label.")
        for label in lines(form["areas"]):
            conn.execute(text("INSERT INTO author_research_area VALUES (:id, :label)"),
                         {"id": user_id, "label": label})
    else:
        conn.execute(text("DELETE FROM author WHERE author_id = :id"), {"id": user_id})

    # ---- reviewer profile + expertise (multivalued) + reviewer pools
    if form["is_reviewer"]:
        years = to_int(form["years_experience"] or 0, "Years of experience")
        conn.execute(text("""
            INSERT INTO reviewer (reviewer_id, years_experience) VALUES (:id, :y)
            ON CONFLICT (reviewer_id) DO UPDATE SET years_experience = EXCLUDED.years_experience"""),
                     {"id": user_id, "y": years})
        conn.execute(text("DELETE FROM reviewer_expertise WHERE reviewer_id = :id"), {"id": user_id})
        if not lines(form["expertise"]):   # Assignment 1 rule, enforced
            raise ValidationError("a reviewer needs at least one expertise-area label.")
        for label in lines(form["expertise"]):
            conn.execute(text("INSERT INTO reviewer_expertise VALUES (:id, :label)"),
                         {"id": user_id, "label": label})
        conn.execute(text("""
            DELETE FROM conference_reviewer
            WHERE reviewer_id = :id AND NOT (conference_id = ANY(:keep))"""),
                     {"id": user_id, "keep": form["pools"]})
        for cid in form["pools"]:
            conn.execute(text("""
                INSERT INTO conference_reviewer (conference_id, reviewer_id) VALUES (:c, :id)
                ON CONFLICT DO NOTHING"""), {"c": cid, "id": user_id})
    else:
        conn.execute(text("DELETE FROM reviewer WHERE reviewer_id = :id"), {"id": user_id})
    return user_id


@app.route("/users/new", methods=["GET", "POST"])
@app.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
def user_edit(user_id=None):
    if request.method == "POST":
        form = user_form_from_request()
        if run_tx(lambda c: save_user(c, user_id, form),
                  lambda uid: f"User #{uid} saved."):
            return redirect(url_for("users"))
    else:
        with engine.connect() as conn:
            form = load_user_form(conn, user_id) if user_id else {"pools": [], "is_author": True}
        if form is None:
            flash("User not found.", "error")
            return redirect(url_for("users"))
    with engine.connect() as conn:
        conferences = q(conn, "SELECT conference_id, acronym, city FROM conference ORDER BY 1")
    return render_template("user_form.html", form=form, user_id=user_id, conferences=conferences)


@app.post("/users/<int:user_id>/delete")
def user_delete(user_id):
    run_tx(lambda c: c.execute(text("DELETE FROM app_user WHERE user_id = :id"), {"id": user_id}),
           f"User #{user_id} deleted together with their profiles, labels and pool memberships.")
    return redirect(url_for("users"))


# ----------------------------------------------------------------------------
# Papers (with authors, keywords and versions)
# ----------------------------------------------------------------------------
@app.route("/papers")
def papers():
    with engine.connect() as conn:
        data = q(conn, """
            SELECT p.paper_id, p.title, p.status, p.submission_date,
                   t.name AS track_name, c.acronym, s.title AS session_title,
                   (SELECT u.given_name || ' ' || u.surname
                      FROM paper_author pa JOIN app_user u ON u.user_id = pa.author_id
                     WHERE pa.paper_id = p.paper_id AND pa.is_corresponding) AS corresponding,
                   (SELECT MAX(version_no) FROM paper_version v WHERE v.paper_id = p.paper_id) AS current_version,
                   (SELECT COUNT(*) FROM review r WHERE r.paper_id = p.paper_id) AS reviews
            FROM paper p
            JOIN track t      ON t.track_id = p.track_id
            JOIN conference c ON c.conference_id = t.conference_id
            LEFT JOIN conference_session s ON s.session_id = p.session_id
            ORDER BY p.paper_id""")
    return render_template("papers.html", papers=data)


@app.route("/papers/<int:paper_id>")
def paper_detail(paper_id):
    with engine.connect() as conn:
        paper = q1(conn, """
            SELECT p.*, t.name AS track_name, c.acronym, s.title AS session_title
            FROM paper p
            JOIN track t      ON t.track_id = p.track_id
            JOIN conference c ON c.conference_id = t.conference_id
            LEFT JOIN conference_session s ON s.session_id = p.session_id
            WHERE p.paper_id = :id""", id=paper_id)
        if paper is None:
            flash("Paper not found.", "error")
            return redirect(url_for("papers"))
        authors = q(conn, """
            SELECT pa.author_position, pa.is_corresponding, u.given_name || ' ' || u.surname AS name, u.email
            FROM paper_author pa JOIN app_user u ON u.user_id = pa.author_id
            WHERE pa.paper_id = :id ORDER BY pa.author_position""", id=paper_id)
        keywords = q(conn, "SELECT keyword FROM paper_keyword WHERE paper_id = :id ORDER BY 1", id=paper_id)
        versions = q(conn, """SELECT * FROM paper_version WHERE paper_id = :id
                              ORDER BY version_no DESC""", id=paper_id)
        reviews = q(conn, """
            SELECT r.*, u.given_name || ' ' || u.surname AS reviewer
            FROM review r JOIN app_user u ON u.user_id = r.reviewer_id
            WHERE r.paper_id = :id ORDER BY r.review_id""", id=paper_id)
    next_version = (versions[0]["version_no"] + 1) if versions else 1
    return render_template("paper_detail.html", paper=paper, authors=authors, keywords=keywords,
                           versions=versions, reviews=reviews, next_version=next_version)


def load_paper_form(conn, paper_id):
    p = q1(conn, "SELECT * FROM paper WHERE paper_id = :id", id=paper_id)
    if p is None:
        return None
    form = dict(p)
    form["keywords"] = "\n".join(r["keyword"] for r in q(
        conn, "SELECT keyword FROM paper_keyword WHERE paper_id = :id ORDER BY 1", id=paper_id))
    form["authors"] = [dict(r) for r in q(conn, """
        SELECT author_id, author_position, is_corresponding FROM paper_author
        WHERE paper_id = :id ORDER BY author_position""", id=paper_id)]
    return form


def paper_form_from_request():
    f = request.form
    form = {k: f.get(k, "").strip() for k in
            ("track_id", "title", "abstract", "submission_date", "status", "session_id",
             "keywords", "file_location")}
    corresponding = f.get("corresponding", "")
    form["authors"] = []
    for i in range(AUTHOR_ROWS):
        aid = f.get(f"author_id_{i}", "").strip()
        if aid:
            form["authors"].append({"author_id": int(aid),
                                    "author_position": f.get(f"position_{i}", "").strip(),
                                    "is_corresponding": corresponding == str(i)})
    return form


def save_paper(conn, paper_id, form):
    required(form, "track_id", "title", "abstract", "submission_date", "status")
    track_id = to_int(form["track_id"], "Track")
    session_id = to_int(form["session_id"], "Session") if form["session_id"] else None
    authors = form["authors"]
    # Assignment 1 rules, enforced: at least one author and keyword, exactly one corresponding author
    if not authors:
        raise ValidationError("a paper needs at least one author.")
    if not lines(form["keywords"]):
        raise ValidationError("a paper needs at least one keyword.")
    if sum(1 for a in authors if a["is_corresponding"]) != 1:
        raise ValidationError("a paper must have exactly one corresponding author.")
    author_ids = [a["author_id"] for a in authors]

    # REQUIRED CHECK 2 - session assignment (covers changes of status, track and session)
    check_session_assignment(conn, form["status"], track_id, session_id)

    values = {"track_id": track_id, "title": form["title"], "abstract": form["abstract"],
              "submission_date": form["submission_date"], "status": form["status"],
              "session_id": session_id}
    if paper_id is None:
        required(form, "file_location")     # optional rule, enforced: a paper has a first version
        paper_id = conn.execute(text("""
            INSERT INTO paper (track_id, title, abstract, submission_date, status, session_id)
            VALUES (:track_id, :title, :abstract, :submission_date, :status, :session_id)
            RETURNING paper_id"""), values).scalar_one()
        conn.execute(text("""
            INSERT INTO paper_version (paper_id, version_no, file_location, change_note)
            VALUES (:id, 1, :loc, 'Initial submission')"""), {"id": paper_id, "loc": form["file_location"]})
    else:
        # REQUIRED CHECK 1 - changing authors must not create a self-review
        check_authors_not_reviewers(conn, paper_id, author_ids)
        conn.execute(text("""
            UPDATE paper SET track_id = :track_id, title = :title, abstract = :abstract,
                   submission_date = :submission_date, status = :status, session_id = :session_id
            WHERE paper_id = :id"""), {**values, "id": paper_id})

    conn.execute(text("DELETE FROM paper_author WHERE paper_id = :id"), {"id": paper_id})
    for a in authors:
        conn.execute(text("""
            INSERT INTO paper_author (paper_id, author_id, author_position, is_corresponding)
            VALUES (:pid, :aid, :pos, :corr)"""),
                     {"pid": paper_id, "aid": a["author_id"],
                      "pos": to_int(a["author_position"], "Author position"),
                      "corr": a["is_corresponding"]})
    conn.execute(text("DELETE FROM paper_keyword WHERE paper_id = :id"), {"id": paper_id})
    for kw in lines(form["keywords"]):
        conn.execute(text("INSERT INTO paper_keyword VALUES (:id, :kw)"), {"id": paper_id, "kw": kw})
    return paper_id


@app.route("/papers/new", methods=["GET", "POST"])
@app.route("/papers/<int:paper_id>/edit", methods=["GET", "POST"])
def paper_edit(paper_id=None):
    if request.method == "POST":
        form = paper_form_from_request()
        saved = run_tx(lambda c: save_paper(c, paper_id, form), lambda pid: f"Paper #{pid} saved.")
        if saved:
            return redirect(url_for("paper_detail", paper_id=saved))
    else:
        with engine.connect() as conn:
            form = load_paper_form(conn, paper_id) if paper_id else {
                "status": "submitted", "submission_date": date.today().isoformat(), "authors": []}
        if form is None:
            flash("Paper not found.", "error")
            return redirect(url_for("papers"))
    with engine.connect() as conn:
        tracks = q(conn, """SELECT t.track_id, t.name, c.acronym FROM track t
                            JOIN conference c ON c.conference_id = t.conference_id ORDER BY 1""")
        sessions = q(conn, """SELECT s.session_id, s.title, c.acronym FROM conference_session s
                              JOIN conference c ON c.conference_id = s.conference_id ORDER BY 1""")
        authors = q(conn, """SELECT a.author_id, u.given_name || ' ' || u.surname AS name
                             FROM author a JOIN app_user u ON u.user_id = a.author_id ORDER BY 2""")
    rows = list(form.get("authors", []))
    rows += [{}] * (AUTHOR_ROWS - len(rows))
    return render_template("paper_form.html", form=form, paper_id=paper_id, tracks=tracks,
                           sessions=sessions, authors=authors, author_rows=rows, statuses=STATUSES)


@app.post("/papers/<int:paper_id>/delete")
def paper_delete(paper_id):
    run_tx(lambda c: c.execute(text("DELETE FROM paper WHERE paper_id = :id"), {"id": paper_id}),
           f"Paper #{paper_id} deleted; its authorships, keywords, versions and reviews "
           "were removed by ON DELETE CASCADE.")
    return redirect(url_for("papers"))


# ---- paper versions (managed inside the paper workflow) ---------------------
@app.post("/papers/<int:paper_id>/versions/add")
def version_add(paper_id):
    f = request.form

    def work(conn):
        required(f, "version_no", "file_location")
        conn.execute(text("""
            INSERT INTO paper_version (paper_id, version_no, file_location, change_note)
            VALUES (:pid, :no, :loc, :note)"""),
                     {"pid": paper_id, "no": to_int(f["version_no"], "Version number"),
                      "loc": f["file_location"].strip(), "note": f.get("change_note", "").strip() or None})
    run_tx(work, "Version added.")
    return redirect(url_for("paper_detail", paper_id=paper_id))


@app.post("/papers/<int:paper_id>/versions/<int:version_no>/update")
def version_update(paper_id, version_no):
    f = request.form

    def work(conn):
        required(f, "file_location")
        conn.execute(text("""
            UPDATE paper_version SET file_location = :loc, change_note = :note
            WHERE paper_id = :pid AND version_no = :no"""),
                     {"pid": paper_id, "no": version_no, "loc": f["file_location"].strip(),
                      "note": f.get("change_note", "").strip() or None})
    run_tx(work, f"Version {version_no} updated.")
    return redirect(url_for("paper_detail", paper_id=paper_id))


@app.post("/papers/<int:paper_id>/versions/<int:version_no>/delete")
def version_delete(paper_id, version_no):
    def work(conn):
        # optional rule, enforced: a paper keeps at least one version
        n = q1(conn, "SELECT COUNT(*) AS n FROM paper_version WHERE paper_id = :id", id=paper_id)["n"]
        if n <= 1:
            raise ValidationError("a paper must keep at least one version.")
        conn.execute(text("DELETE FROM paper_version WHERE paper_id = :pid AND version_no = :no"),
                     {"pid": paper_id, "no": version_no})
    run_tx(work, f"Version {version_no} deleted.")
    return redirect(url_for("paper_detail", paper_id=paper_id))


# ----------------------------------------------------------------------------
# Reviews
# ----------------------------------------------------------------------------
@app.route("/reviews")
def reviews():
    with engine.connect() as conn:
        data = q(conn, """
            SELECT r.*, p.title, u.given_name || ' ' || u.surname AS reviewer
            FROM review r
            JOIN paper p    ON p.paper_id = r.paper_id
            JOIN app_user u ON u.user_id = r.reviewer_id
            ORDER BY r.review_id""")
    return render_template("reviews.html", reviews=data)


def save_review(conn, review_id, form):
    required(form, "paper_id", "reviewer_id", "overall_score", "recommendation",
             "comments_for_authors", "review_submission_date")
    paper_id = to_int(form["paper_id"], "Paper")
    reviewer_id = to_int(form["reviewer_id"], "Reviewer")

    # REQUIRED CHECK 1 - no self-reviews
    check_no_self_review(conn, paper_id, reviewer_id)

    if q1(conn, "SELECT 1 AS ok FROM paper WHERE paper_id = :pid", pid=paper_id) is None:
        raise ValidationError("the selected paper does not exist.")

    values = {"paper_id": paper_id, "reviewer_id": reviewer_id,
              "score": to_int(form["overall_score"], "Overall score"),
              "rec": form["recommendation"], "comments": form["comments_for_authors"],
              "conf": form["confidential_comments"] or None, "d": form["review_submission_date"]}
    if review_id is None:
        return conn.execute(text("""
            INSERT INTO review (paper_id, reviewer_id, overall_score, recommendation,
                                comments_for_authors, confidential_comments, review_submission_date)
            VALUES (:paper_id, :reviewer_id, :score, :rec, :comments, :conf, :d)
            RETURNING review_id"""), values).scalar_one()
    conn.execute(text("""
        UPDATE review SET paper_id = :paper_id, reviewer_id = :reviewer_id, overall_score = :score,
               recommendation = :rec, comments_for_authors = :comments,
               confidential_comments = :conf, review_submission_date = :d
        WHERE review_id = :id"""), {**values, "id": review_id})
    return review_id


@app.route("/reviews/new", methods=["GET", "POST"])
@app.route("/reviews/<int:review_id>/edit", methods=["GET", "POST"])
def review_edit(review_id=None):
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in
                ("paper_id", "reviewer_id", "overall_score", "recommendation",
                 "comments_for_authors", "confidential_comments", "review_submission_date")}
        if run_tx(lambda c: save_review(c, review_id, form), lambda rid: f"Review #{rid} saved."):
            return redirect(url_for("reviews"))
    else:
        with engine.connect() as conn:
            form = (q1(conn, "SELECT * FROM review WHERE review_id = :id", id=review_id)
                    if review_id else {"review_submission_date": date.today().isoformat(),
                                       "paper_id": request.args.get("paper_id", "")})
        if form is None:
            flash("Review not found.", "error")
            return redirect(url_for("reviews"))
    with engine.connect() as conn:
        paper_list = q(conn, "SELECT paper_id, title, status FROM paper ORDER BY paper_id")
        reviewer_list = q(conn, """SELECT r.reviewer_id, u.given_name || ' ' || u.surname AS name
                                   FROM reviewer r JOIN app_user u ON u.user_id = r.reviewer_id ORDER BY 2""")
    return render_template("review_form.html", form=form, review_id=review_id, papers=paper_list,
                           reviewers=reviewer_list, recommendations=RECOMMENDATIONS)


@app.post("/reviews/<int:review_id>/delete")
def review_delete(review_id):
    run_tx(lambda c: c.execute(text("DELETE FROM review WHERE review_id = :id"), {"id": review_id}),
           f"Review #{review_id} deleted.")
    return redirect(url_for("reviews"))


# ----------------------------------------------------------------------------
# Sessions
# ----------------------------------------------------------------------------
@app.route("/sessions")
def sessions():
    with engine.connect() as conn:
        data = q(conn, """
            SELECT s.*, c.acronym, c.city, u.given_name || ' ' || u.surname AS chair,
                   (SELECT string_agg('#' || p.paper_id || ' ' || p.title, '; ' ORDER BY p.paper_id)
                      FROM paper p WHERE p.session_id = s.session_id) AS papers
            FROM conference_session s
            JOIN conference c ON c.conference_id = s.conference_id
            JOIN app_user u   ON u.user_id = s.chair_id
            ORDER BY s.session_id""")
    return render_template("sessions.html", sessions=data)


def save_session(conn, session_id, form):
    required(form, "conference_id", "title", "session_date", "start_time", "end_time",
             "room_label", "chair_id")
    conference_id = to_int(form["conference_id"], "Conference")
    chair_id = to_int(form["chair_id"], "Chair")

    # optional rule, enforced (also by a composite foreign key): chair is in the conference pool
    if not q1(conn, """SELECT 1 AS ok FROM conference_reviewer
                       WHERE conference_id = :c AND reviewer_id = :r""", c=conference_id, r=chair_id):
        raise ValidationError("the chair must belong to the reviewer pool of the selected conference.")

    values = {"c": conference_id, "title": form["title"], "d": form["session_date"],
              "st": form["start_time"], "et": form["end_time"], "room": form["room_label"],
              "chair": chair_id}
    if session_id is None:
        return conn.execute(text("""
            INSERT INTO conference_session (conference_id, title, session_date, start_time,
                                            end_time, room_label, chair_id)
            VALUES (:c, :title, :d, :st, :et, :room, :chair) RETURNING session_id"""),
                            values).scalar_one()

    # REQUIRED CHECK 2 - changing the session's conference must not strand scheduled papers
    conflict = q(conn, """
        SELECT p.paper_id, c.acronym
        FROM paper p
        JOIN track t      ON t.track_id = p.track_id
        JOIN conference c ON c.conference_id = t.conference_id
        WHERE p.session_id = :sid AND t.conference_id <> :c
        ORDER BY p.paper_id""", sid=session_id, c=conference_id)
    if conflict:
        ids = ", ".join(f"#{r['paper_id']}" for r in conflict)
        raise ValidationError("invalid session assignment - this session still holds paper(s) "
                              f"{ids} whose track belongs to {conflict[0]['acronym']}. "
                              "Unassign them before moving the session to another conference.")
    conn.execute(text("""
        UPDATE conference_session SET conference_id = :c, title = :title, session_date = :d,
               start_time = :st, end_time = :et, room_label = :room, chair_id = :chair
        WHERE session_id = :id"""), {**values, "id": session_id})
    return session_id


@app.route("/sessions/new", methods=["GET", "POST"])
@app.route("/sessions/<int:session_id>/edit", methods=["GET", "POST"])
def session_edit(session_id=None):
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in
                ("conference_id", "title", "session_date", "start_time", "end_time",
                 "room_label", "chair_id")}
        if run_tx(lambda c: save_session(c, session_id, form), lambda sid: f"Session #{sid} saved."):
            return redirect(url_for("sessions"))
    else:
        with engine.connect() as conn:
            form = (q1(conn, "SELECT * FROM conference_session WHERE session_id = :id", id=session_id)
                    if session_id else {})
        if form is None:
            flash("Session not found.", "error")
            return redirect(url_for("sessions"))
    with engine.connect() as conn:
        conferences = q(conn, "SELECT conference_id, acronym, city FROM conference ORDER BY 1")
        chairs = q(conn, """
            SELECT r.reviewer_id, u.given_name || ' ' || u.surname AS name,
                   (SELECT string_agg(c.acronym, ', ' ORDER BY c.conference_id)
                      FROM conference_reviewer cr JOIN conference c ON c.conference_id = cr.conference_id
                     WHERE cr.reviewer_id = r.reviewer_id) AS pools
            FROM reviewer r JOIN app_user u ON u.user_id = r.reviewer_id ORDER BY 2""")
    return render_template("session_form.html", form=form, session_id=session_id,
                           conferences=conferences, chairs=chairs)


@app.post("/sessions/<int:session_id>/delete")
def session_delete(session_id):
    run_tx(lambda c: c.execute(text("DELETE FROM conference_session WHERE session_id = :id"),
                               {"id": session_id}),
           f"Session #{session_id} deleted; papers that were scheduled in it are now unscheduled "
           "(ON DELETE SET NULL).")
    return redirect(url_for("sessions"))


# ----------------------------------------------------------------------------
def init_database_if_empty():
    """First start on a fresh database: create the schema and load the seed data."""
    with engine.connect() as conn:
        exists = conn.execute(text("SELECT to_regclass('public.app_user')")).scalar()
    if exists is None:
        reset_database(engine)


init_database_if_empty()

if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
