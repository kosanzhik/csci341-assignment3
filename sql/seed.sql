-- CSCI 341 Assignment 3 - seed data (all fictional).
-- Run after schema.sql. Explicit ids keep the documented query parameters stable.

-- ---------------------------------------------------------------- users (12)
INSERT INTO app_user (user_id, given_name, surname, email, affiliation, country, phone_number) VALUES
 (1,  'Arman',   'Armanov',     'arman.armanov@example.com',     'Nazarbayev University',          'Kazakhstan', '+77010000001'),
 (2,  'Amina',   'Aminova',     'amina.aminova@example.com',     'Nazarbayev University',          'Kazakhstan', '+77010000002'),
 (3,  'Dana',    'Serikova',    'dana.serikova@example.com',     'Astana IT University',           'Kazakhstan', '+77010000003'),
 (4,  'Timur',   'Bekov',       'timur.bekov@example.com',       'KBTU',                           'Kazakhstan', '+77010000004'),
 (5,  'Yerlan',  'Kassymov',    'yerlan.kassymov@example.com',   'Satbayev University',            'Kazakhstan', '+77010000005'),
 (6,  'Madina',  'Omarova',     'madina.omarova@example.com',    'Al-Farabi KazNU',                'Kazakhstan', '+77010000006'),
 (7,  'Ruslan',  'Akhmetov',    'ruslan.akhmetov@example.com',   'Eurasian National University',   'Kazakhstan', '+77010000007'),
 (8,  'Saule',   'Zhumabayeva', 'saule.zhumabayeva@example.com', 'Nazarbayev University',          'Kazakhstan', '+77010000008'),
 (9,  'Daniyar', 'Iskakov',     'daniyar.iskakov@example.com',   'Tashkent University of IT',      'Uzbekistan', '+99890000009'),
 (10, 'Aliya',   'Tulegenova',  'aliya.tulegenova@example.com',  'SDU University',                 'Kazakhstan', '+77010000010'),
 (11, 'Bolat',   'Sadykov',     'bolat.sadykov@example.com',     'Karaganda Technical University', 'Kazakhstan', '+77010000011'),
 (12, 'Zarina',  'Mukanova',    'zarina.mukanova@example.com',   'American University of Central Asia', 'Kyrgyzstan', '+99670000012');

-- author-only: 2, 5, 6, 10 | reviewer-only: 1, 7, 8, 11, 12 | both roles: 3, 4, 9
INSERT INTO author (author_id, orcid) VALUES
 (2, '0000-0002-1111-0002'), (3, '0000-0002-1111-0003'), (4, NULL),
 (5, '0000-0002-1111-0005'), (6, NULL), (9, '0000-0002-1111-0009'), (10, '0000-0002-1111-0010');

INSERT INTO author_research_area (author_id, area_label) VALUES
 (2, 'Databases'), (2, 'Query Optimization'),
 (3, 'Information Retrieval'), (3, 'Databases'),
 (4, 'Distributed Systems'),
 (5, 'Databases'), (5, 'Machine Learning'),
 (6, 'Machine Learning'), (6, 'Computer Vision'),
 (9, 'Natural Language Processing'),
 (10, 'Machine Learning'), (10, 'Natural Language Processing');

INSERT INTO reviewer (reviewer_id, years_experience) VALUES
 (1, 8), (3, 4), (4, 2), (7, 10), (8, 6), (9, 3), (11, 1), (12, 5);

INSERT INTO reviewer_expertise (reviewer_id, area_label) VALUES
 (1, 'Databases'), (1, 'Machine Learning'),
 (3, 'Databases'), (3, 'Information Retrieval'),
 (4, 'Databases'), (4, 'Distributed Systems'),
 (7, 'Machine Learning'), (7, 'Computer Vision'),
 (8, 'Databases'), (8, 'Data Mining'),
 (9, 'Natural Language Processing'), (9, 'Machine Learning'),
 (11, 'Security'),
 (12, 'Distributed Systems'), (12, 'Databases');

-- ---------------------------------------------------------------- conferences (3)
-- 1 = Astana, 2 = Almaty (elsewhere), 3 = Tashkent (elsewhere, has no papers)
INSERT INTO conference (conference_id, name, acronym, description, city, country,
                        start_date, end_date, submission_deadline, review_deadline) VALUES
 (1, 'Astana International Conference on Data Science', 'AICDS 2026',
     'Annual meeting on data management and data-driven systems.',
     'Astana', 'Kazakhstan', '2026-12-10', '2026-12-12', '2026-09-15', '2026-10-30'),
 (2, 'Central Asian Symposium on Language and Systems', 'CASLS 2027',
     'Regional symposium on language technology and large-scale systems.',
     'Almaty', 'Kazakhstan', '2027-03-18', '2027-03-20', '2026-11-01', '2026-12-20'),
 (3, 'Silk Road Workshop on Cloud Data', 'SRWCD 2027',
     'One-day workshop on cloud data platforms. Call for papers not yet open.',
     'Tashkent', 'Uzbekistan', '2027-06-05', '2027-06-05', '2027-02-01', '2027-03-15');

INSERT INTO conference_host (conference_id, host_name) VALUES
 (1, 'Nazarbayev University'), (1, 'Astana IT University'),
 (2, 'KBTU'), (2, 'Al-Farabi KazNU'),
 (3, 'Tashkent University of IT');

INSERT INTO conference_reviewer (conference_id, reviewer_id) VALUES
 (1, 1), (1, 3), (1, 4), (1, 7), (1, 8), (1, 11),
 (2, 1), (2, 7), (2, 8), (2, 9), (2, 12),
 (3, 8), (3, 11), (3, 12);

-- Track 3 is an empty track inside a conference that has papers; track 6 belongs to
-- the conference with no papers.
INSERT INTO track (track_id, conference_id, name, description, research_area, coordinator_id) VALUES
 (1, 1, 'Database Systems',            'Storage, indexing and query processing.',      'Databases',                   1),
 (2, 1, 'Machine Learning',            'Learning methods and applications.',            'Machine Learning',            7),
 (3, 1, 'Data Ethics',                 'Fairness, privacy and governance of data.',     'Data Ethics',                 8),
 (4, 2, 'Natural Language Processing', 'Text and speech processing.',                   'Natural Language Processing', 9),
 (5, 2, 'Distributed Systems',         'Consensus, replication and scalability.',       'Distributed Systems',         12),
 (6, 3, 'Cloud Data Management',       'Cloud-native storage and analytics.',           'Databases',                   8);

-- Session 3 is the empty session in Astana (deleted by task 4.2).
-- Session 5 is empty too, but in Tashkent, so task 4.2 must keep it.
INSERT INTO conference_session (session_id, conference_id, title, session_date,
                                start_time, end_time, room_label, chair_id) VALUES
 (1, 1, 'Query Processing',      '2026-12-10', '10:00', '11:30', 'Hall A',   3),
 (2, 1, 'Learning Systems',      '2026-12-11', '14:00', '15:30', 'Hall B',   7),
 (3, 1, 'Poster Overflow',       '2026-12-12', '09:00', '10:00', 'Foyer',    8),
 (4, 2, 'Language Technologies', '2027-03-18', '11:00', '12:30', 'Room 201', 9),
 (5, 3, 'Opening Workshop',      '2027-06-05', '09:30', '11:00', 'Room 1',   12);

-- ---------------------------------------------------------------- papers (14)
INSERT INTO paper (paper_id, track_id, title, abstract, submission_date, status, session_id) VALUES
 (1,  1, 'Adaptive Join Ordering for Analytical Workloads',
      'We present an adaptive join ordering strategy that re-plans queries at run time using observed cardinalities.',
      '2026-09-01', 'accepted', 1),
 (2,  1, 'Learned Index Structures on Skewed Data',
      'We study how learned indexes behave under skew and propose a hybrid B-tree fallback.',
      '2026-09-03', 'accepted', 1),
 (3,  2, 'Explaining Gradient Boosted Trees to Domain Experts',
      'Machine Learning models are hard to audit; we propose compact rule summaries for boosted trees.',
      '2026-09-05', 'accepted', 2),
 (4,  2, 'Few-Shot Classification of Kazakh News',
      'Using machine learning with only a handful of labelled examples, we classify Kazakh-language news articles.',
      '2026-09-07', 'accepted', NULL),
 (5,  1, 'A Survey of Key-Value Store Compaction',
      'This survey reviews compaction policies in log-structured key-value stores.',
      '2026-09-08', 'rejected', NULL),
 (6,  2, 'Cardinality Estimation with Neural Networks',
      'We apply MACHINE LEARNING to cardinality estimation and compare it against histogram baselines.',
      '2026-09-10', 'under review', NULL),
 (7,  1, 'Schema Evolution Without Downtime',
      'We describe an online schema change protocol for relational databases.',
      '2026-09-14', 'submitted', NULL),
 (8,  1, 'Materialized View Selection Revisited',
      'A cost model for choosing materialized views under a storage budget.',
      '2026-09-02', 'withdrawn', NULL),
 (9,  4, 'Tokenization for Agglutinative Languages',
      'We compare subword tokenizers on Kazakh and Uzbek corpora.',
      '2026-10-10', 'withdrawn', NULL),
 (10, 4, 'Cross-Lingual Search over Central Asian Languages',
      'A retrieval system that answers queries across Kazakh, Uzbek and Kyrgyz documents.',
      '2026-10-12', 'accepted', 4),
 (11, 5, 'Leader Election Under Partial Synchrony',
      'We analyse a simplified leader election protocol and its failure modes.',
      '2026-10-15', 'rejected', NULL),
 (12, 4, 'Speech Recognition for Low-Resource Dialects',
      'An acoustic model trained on forty hours of dialect speech.',
      '2026-10-18', 'withdrawn', NULL),
 (13, 5, 'Geo-Replicated Transactions at the Edge',
      'A commit protocol that tolerates slow links between edge sites.',
      '2026-10-20', 'under review', NULL),
 (14, 2, 'Benchmarking AutoML Tools',
      'We benchmark five AutoML frameworks on tabular datasets.',
      '2026-09-12', 'rejected', NULL);

-- Exactly one corresponding author per paper. Amina (2) is corresponding on the
-- withdrawn papers 8 and 9; on withdrawn paper 12 she is only a co-author.
INSERT INTO paper_author (paper_id, author_id, author_position, is_corresponding) VALUES
 (1, 2, 1, TRUE),  (1, 5, 2, FALSE),
 (2, 9, 1, TRUE),  (2, 6, 2, FALSE),
 (3, 6, 1, TRUE),  (3, 10, 2, FALSE), (3, 5, 3, FALSE),
 (4, 10, 1, TRUE),
 (5, 5, 1, TRUE),  (5, 4, 2, FALSE),
 (6, 2, 1, TRUE),  (6, 3, 2, FALSE),
 (7, 6, 1, TRUE),
 (8, 2, 1, TRUE),  (8, 5, 2, FALSE),
 (9, 2, 1, TRUE),
 (10, 3, 1, TRUE), (10, 4, 2, FALSE),
 (11, 4, 1, TRUE),
 (12, 10, 1, TRUE), (12, 2, 2, FALSE),
 (13, 5, 1, TRUE),
 (14, 9, 1, TRUE);

INSERT INTO paper_keyword (paper_id, keyword) VALUES
 (1, 'query optimization'), (1, 'joins'),
 (2, 'indexing'), (2, 'learned indexes'),
 (3, 'explainability'), (3, 'boosting'),
 (4, 'few-shot learning'), (4, 'text classification'),
 (5, 'key-value stores'),
 (6, 'cardinality estimation'), (6, 'neural networks'),
 (7, 'schema evolution'),
 (8, 'materialized views'), (8, 'cost models'),
 (9, 'tokenization'),
 (10, 'information retrieval'), (10, 'multilingual'),
 (11, 'consensus'),
 (12, 'speech recognition'),
 (13, 'transactions'), (13, 'edge computing'),
 (14, 'automl');

-- Paper 1 has three versions, paper 2 has a gap (1, 3): the highest number is current.
INSERT INTO paper_version (paper_id, version_no, file_location, uploaded_at, change_note) VALUES
 (1, 1, '/files/papers/1/v1.pdf', '2026-09-01 10:15:00', NULL),
 (1, 2, '/files/papers/1/v2.pdf', '2026-10-20 16:40:00', 'Addressed reviewer comments'),
 (1, 3, '/files/papers/1/v3.pdf', '2026-11-05 09:05:00', 'Camera-ready version'),
 (2, 1, '/files/papers/2/v1.pdf', '2026-09-03 12:00:00', NULL),
 (2, 3, '/files/papers/2/v3.pdf', '2026-11-02 18:30:00', 'Camera-ready version (v2 was discarded)'),
 (3, 1, '/files/papers/3/v1.pdf', '2026-09-05 08:20:00', NULL),
 (4, 1, '/files/papers/4/v1.pdf', '2026-09-07 11:11:00', NULL),
 (5, 1, '/files/papers/5/v1.pdf', '2026-09-08 13:45:00', NULL),
 (6, 1, '/files/papers/6/v1.pdf', '2026-09-10 15:00:00', NULL),
 (7, 1, '/files/papers/7/v1.pdf', '2026-09-14 23:10:00', NULL),
 (8, 1, '/files/papers/8/v1.pdf', '2026-09-02 09:00:00', NULL),
 (8, 2, '/files/papers/8/v2.pdf', '2026-09-20 09:30:00', 'Fixed the cost model section'),
 (9, 1, '/files/papers/9/v1.pdf', '2026-10-10 10:00:00', NULL),
 (10, 1, '/files/papers/10/v1.pdf', '2026-10-12 14:00:00', NULL),
 (10, 2, '/files/papers/10/v2.pdf', '2026-11-20 17:00:00', 'Added Kyrgyz evaluation'),
 (11, 1, '/files/papers/11/v1.pdf', '2026-10-15 19:00:00', NULL),
 (12, 1, '/files/papers/12/v1.pdf', '2026-10-18 08:00:00', NULL),
 (13, 1, '/files/papers/13/v1.pdf', '2026-10-20 21:00:00', NULL),
 (14, 1, '/files/papers/14/v1.pdf', '2026-09-12 07:30:00', NULL);

-- ---------------------------------------------------------------- reviews (19, all completed)
-- No reviewer reviews their own paper; every reviewer is in the paper's conference pool.
-- Review counts: Arman 5, Ruslan 4, Dana 3, Saule 3, Daniyar 2, Timur 1, Zarina 1, Bolat 0.
INSERT INTO review (review_id, paper_id, reviewer_id, overall_score, recommendation,
                    comments_for_authors, confidential_comments, review_submission_date) VALUES
 (1,  1,  1,  5, 'accept', 'Strong evaluation and a clear contribution.',          'Top paper of the track.', '2026-10-05'),
 (2,  1,  3,  4, 'accept', 'Well written; please add a TPC-DS experiment.',        NULL,                      '2026-10-07'),
 (3,  1,  7,  4, 'accept', 'Solid work, minor presentation issues.',               NULL,                      '2026-10-09'),
 (4,  2,  1,  4, 'accept', 'Interesting hybrid design.',                           NULL,                      '2026-10-06'),
 (5,  2,  8,  5, 'accept', 'Convincing results on skewed data.',                   'Candidate for best paper.', '2026-10-08'),
 (6,  3,  7,  5, 'accept', 'Very useful for practitioners.',                       NULL,                      '2026-10-10'),
 (7,  3,  1,  4, 'accept', 'Good idea; the user study is small.',                  NULL,                      '2026-10-11'),
 (8,  4,  8,  4, 'accept', 'Nice dataset contribution.',                           NULL,                      '2026-10-12'),
 (9,  4,  3,  3, 'accept', 'Borderline, but the dataset is valuable.',             'Weak accept.',            '2026-10-13'),
 (10, 5,  1,  2, 'reject', 'Coverage is too narrow for a survey.',                 NULL,                      '2026-10-14'),
 (11, 5,  7,  1, 'reject', 'No new insight beyond existing surveys.',              NULL,                      '2026-10-15'),
 (12, 6,  4,  3, 'accept', 'Promising; needs more baselines.',                     NULL,                      '2026-10-20'),
 (13, 8,  8,  2, 'reject', 'The cost model is not validated.',                     NULL,                      '2026-09-18'),
 (14, 10, 9,  5, 'accept', 'Excellent multilingual evaluation.',                   NULL,                      '2026-11-25'),
 (15, 10, 12, 4, 'accept', 'Clear system description.',                            NULL,                      '2026-11-26'),
 (16, 11, 9,  2, 'reject', 'The proof sketch has a gap.',                          'Authors may resubmit.',   '2026-11-27'),
 (17, 11, 1,  2, 'reject', 'Assumptions are too strong.',                          NULL,                      '2026-11-28'),
 (18, 14, 7,  2, 'reject', 'Benchmark set is too small.',                          NULL,                      '2026-10-16'),
 (19, 14, 3,  3, 'reject', 'Useful, but not enough analysis.',                     NULL,                      '2026-10-17');

-- Explicit ids were used above, so move every sequence past the seeded rows.
SELECT setval(pg_get_serial_sequence('app_user', 'user_id'),              (SELECT MAX(user_id) FROM app_user));
SELECT setval(pg_get_serial_sequence('conference', 'conference_id'),      (SELECT MAX(conference_id) FROM conference));
SELECT setval(pg_get_serial_sequence('track', 'track_id'),                (SELECT MAX(track_id) FROM track));
SELECT setval(pg_get_serial_sequence('conference_session', 'session_id'), (SELECT MAX(session_id) FROM conference_session));
SELECT setval(pg_get_serial_sequence('paper', 'paper_id'),                (SELECT MAX(paper_id) FROM paper));
SELECT setval(pg_get_serial_sequence('review', 'review_id'),              (SELECT MAX(review_id) FROM review));
