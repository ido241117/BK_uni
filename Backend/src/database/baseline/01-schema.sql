-- New schema, derived from the domain model (report Section 2, Domain Model).
-- Run on an empty database:  psql -d bk_uni_3 -f 01-schema.sql
-- Conventions:
--   * Each table maps one class, or a many-to-many association / multi-valued attribute of that class.
--   * No audit columns (created_by, updated_by): the audit function was dropped.
--   * A real semester is stored as the 3-digit myBK code YYK (YY = last 2 digits of the academic year's start, K = 1, 2, 3 = summer).
--   * "Same curriculum" constraints are kept by composite foreign keys (..., curriculum_id).

BEGIN;

CREATE SCHEMA IF NOT EXISTS bk_uni;
SET search_path = bk_uni;

-- ---------------------------------------------------------------- shared types
CREATE DOMAIN semester_code AS smallint
  CHECK (VALUE BETWEEN 101 AND 993 AND VALUE % 10 IN (1, 2, 3));

CREATE TYPE user_role          AS ENUM ('student', 'admin');
CREATE TYPE block_kind         AS ENUM ('normal', 'graduation', 'graduation_condition', 'specialization');
CREATE TYPE group_scope        AS ENUM ('listed', 'any');
CREATE TYPE relation_type      AS ENUM ('prerequisite', 'prior', 'corequisite', 'recommended');
CREATE TYPE course_status      AS ENUM ('in_progress', 'passed', 'failed');
CREATE TYPE assumption_kind    AS ENUM ('will_pass', 'will_fail', 'offered', 'not_offered');

-- ================================================================ REFERENCE DATA

-- Curriculum
CREATE TABLE curricula (
  id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code                    varchar(40)  NOT NULL UNIQUE,
  name                    varchar(255) NOT NULL,
  cohort                  smallint     NOT NULL CHECK (cohort BETWEEN 2000 AND 2100),
  duration_years          smallint     NOT NULL CHECK (duration_years BETWEEN 1 AND 8),
  min_semester_credits    smallint     NOT NULL CHECK (min_semester_credits >= 0),
  max_semester_credits    smallint     NOT NULL CHECK (max_semester_credits >= min_semester_credits),
  specialization_required boolean      NOT NULL DEFAULT false
);

-- Specialization ◆ Curriculum
CREATE TABLE specializations (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  curriculum_id uuid         NOT NULL REFERENCES curricula (id) ON DELETE CASCADE,
  code          varchar(40)  NOT NULL,
  name          varchar(255) NOT NULL,
  UNIQUE (curriculum_id, code),
  UNIQUE (id, curriculum_id)
);

-- Course (shared catalogue)
CREATE TABLE courses (
  id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code    varchar(20)  NOT NULL UNIQUE,
  name    varchar(255) NOT NULL,
  credits smallint     NOT NULL CHECK (credits >= 0)
);

-- Course.offered semesters [*]
CREATE TABLE course_offerings (
  course_id uuid          NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
  semester  semester_code NOT NULL,
  PRIMARY KEY (course_id, semester)
);

-- Curriculum course ◆ Curriculum, → Course.  {unique per (curriculum, course)} = primary key.
CREATE TABLE curriculum_courses (
  curriculum_id    uuid     NOT NULL REFERENCES curricula (id) ON DELETE CASCADE,
  course_id        uuid     NOT NULL REFERENCES courses (id) ON DELETE RESTRICT,
  recommended_year smallint CHECK (recommended_year BETWEEN 1 AND 8),
  recommended_term smallint CHECK (recommended_term IN (1, 2)),
  PRIMARY KEY (curriculum_id, course_id),
  CHECK ((recommended_year IS NULL) = (recommended_term IS NULL))
);

-- Knowledge block ◆ Curriculum
-- code: myBK block code (the text part of "(16) DIEUKIEN_TOTNGHIEP" in the Excel file), required in curriculum file v1.
--       Not unique within a curriculum: myBK has several blocks with the same code (e.g. three CHUYENNGANH blocks).
--       NULL only in data copied from the old DB when the code could not be inferred with certainty.
-- kind: derived from code, never written by hand, so it always matches the code.
CREATE TABLE knowledge_blocks (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  curriculum_id uuid         NOT NULL REFERENCES curricula (id) ON DELETE CASCADE,
  name          varchar(255) NOT NULL,
  code          varchar(40)  CHECK (code ~ '^[A-Z0-9_]+$'),
  kind          block_kind   NOT NULL GENERATED ALWAYS AS (
                  CASE
                    WHEN code IN ('DIEUKIEN_TOTNGHIEP', 'CC_GDQP', 'CC_GDTC') THEN 'graduation_condition'::block_kind
                    WHEN code = 'TOTNGHIEP'                                  THEN 'graduation'::block_kind
                    WHEN code = 'CHUYENNGANH'                                THEN 'specialization'::block_kind
                    ELSE 'normal'::block_kind
                  END) STORED,
  UNIQUE (curriculum_id, name),
  UNIQUE (id, curriculum_id)
);

-- Knowledge block *—* Curriculum course ("classifies")
CREATE TABLE knowledge_block_courses (
  block_id      uuid NOT NULL,
  curriculum_id uuid NOT NULL,
  course_id     uuid NOT NULL,
  PRIMARY KEY (block_id, course_id),
  FOREIGN KEY (block_id, curriculum_id) REFERENCES knowledge_blocks (id, curriculum_id) ON DELETE CASCADE,
  FOREIGN KEY (curriculum_id, course_id) REFERENCES curriculum_courses (curriculum_id, course_id) ON DELETE CASCADE
);
-- Reverse lookup "which blocks contain this course" (UC05, UC06) and cascade delete when UC10 removes a course from a curriculum.
CREATE INDEX knowledge_block_courses_course_idx ON knowledge_block_courses (curriculum_id, course_id);

-- Elective group ◆ Curriculum.  Root: no specialization, no parent.  Subgroup: both.
CREATE TABLE elective_groups (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  curriculum_id     uuid         NOT NULL REFERENCES curricula (id) ON DELETE CASCADE,
  name              varchar(255) NOT NULL,
  required_count    smallint     CHECK (required_count > 0),
  required_credits  smallint     CHECK (required_credits > 0),
  scope             group_scope  NOT NULL DEFAULT 'listed',
  specialization_id uuid,
  parent_id         uuid,
  UNIQUE (id, curriculum_id),
  CHECK (required_count IS NOT NULL OR required_credits IS NOT NULL),
  CHECK ((specialization_id IS NULL) = (parent_id IS NULL)),
  CHECK (parent_id IS NULL OR parent_id <> id),
  FOREIGN KEY (specialization_id, curriculum_id) REFERENCES specializations (id, curriculum_id) ON DELETE CASCADE,
  FOREIGN KEY (parent_id, curriculum_id) REFERENCES elective_groups (id, curriculum_id) ON DELETE CASCADE
);
CREATE INDEX ON elective_groups (parent_id);

-- Elective group *—* Curriculum course ("includes"), only for groups with scope 'listed'
CREATE TABLE elective_group_courses (
  group_id      uuid NOT NULL,
  curriculum_id uuid NOT NULL,
  course_id     uuid NOT NULL,
  PRIMARY KEY (group_id, course_id),
  FOREIGN KEY (group_id, curriculum_id) REFERENCES elective_groups (id, curriculum_id) ON DELETE CASCADE,
  FOREIGN KEY (curriculum_id, course_id) REFERENCES curriculum_courses (curriculum_id, course_id) ON DELETE CASCADE
);
-- Reverse lookup "which groups contain this course" and cascade delete when UC10 removes a course from a curriculum.
CREATE INDEX elective_group_courses_course_idx ON elective_group_courses (curriculum_id, course_id);

-- Course relation: between two curriculum courses of the same curriculum
CREATE TABLE course_relations (
  curriculum_id     uuid          NOT NULL,
  course_id         uuid          NOT NULL,
  related_course_id uuid          NOT NULL,
  type              relation_type NOT NULL,
  PRIMARY KEY (curriculum_id, course_id, related_course_id, type),
  CHECK (course_id <> related_course_id),
  FOREIGN KEY (curriculum_id, course_id) REFERENCES curriculum_courses (curriculum_id, course_id) ON DELETE CASCADE,
  FOREIGN KEY (curriculum_id, related_course_id) REFERENCES curriculum_courses (curriculum_id, course_id) ON DELETE CASCADE
);
CREATE INDEX ON course_relations (curriculum_id, related_course_id);

-- Course outline → Course.  Content is a document read as a whole (jsonb); content_hash detects changes on re-import.
CREATE TABLE course_outlines (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id    uuid          NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
  version      varchar(20)   NOT NULL,
  applies_from semester_code,
  content      jsonb         NOT NULL,
  content_hash char(32)      NOT NULL,
  UNIQUE (course_id, version)
);

-- Course outline *—* Course ("states relation {type}"): the part compared with course_relations (UC12)
CREATE TABLE course_outline_relations (
  outline_id        uuid          NOT NULL REFERENCES course_outlines (id) ON DELETE CASCADE,
  related_course_id uuid          NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
  type              relation_type NOT NULL,
  PRIMARY KEY (outline_id, related_course_id, type)
);

-- ================================================================ STUDENT DATA

-- Account
CREATE TABLE users (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email         varchar(255) NOT NULL,
  password_hash varchar(255) NOT NULL,
  role          user_role    NOT NULL DEFAULT 'student',
  created_at    timestamptz  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_email_lower_key ON users (lower(email));

-- Sign-in session (architecture decision D8: sessions are stored on the server so that signing out revokes at once).
-- Technical table, not in the domain model. Deleting an account deletes all its sessions.
CREATE TABLE auth_sessions (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id    uuid        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (expires_at > created_at)
);
CREATE INDEX auth_sessions_user_idx ON auth_sessions (user_id);

-- Academic profile (1–0..1 with a student account). The specialization must belong to the profile's curriculum.
CREATE TABLE student_profiles (
  user_id           uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
  curriculum_id     uuid NOT NULL REFERENCES curricula (id) ON DELETE RESTRICT,
  specialization_id uuid,
  current_semester  semester_code,
  FOREIGN KEY (specialization_id, curriculum_id) REFERENCES specializations (id, curriculum_id)
);

-- Course result ◆ Profile, → Course.  {unique per (profile, course)} = primary key.
-- No row for a course not yet taken.  Which group a course counts toward is not stored: derived from curriculum + specialization (FR-2.9).
CREATE TABLE student_course_results (
  user_id      uuid          NOT NULL REFERENCES student_profiles (user_id) ON DELETE CASCADE,
  course_id    uuid          NOT NULL REFERENCES courses (id) ON DELETE RESTRICT,
  status       course_status NOT NULL,
  score        numeric(4, 2) CHECK (score BETWEEN 0 AND 10),
  letter_grade varchar(3),
  PRIMARY KEY (user_id, course_id)
);

-- Plan ◆ Profile.  {at most one baseline per profile} = partial unique index.
CREATE TABLE plans (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid         NOT NULL REFERENCES student_profiles (user_id) ON DELETE CASCADE,
  name        varchar(120) NOT NULL,
  is_baseline boolean      NOT NULL DEFAULT false,
  created_at  timestamptz  NOT NULL DEFAULT now(),
  UNIQUE (user_id, name)
);
CREATE UNIQUE INDEX plans_one_baseline_per_user ON plans (user_id) WHERE is_baseline;

-- Planned course ◆ Plan
CREATE TABLE plan_courses (
  plan_id   uuid          NOT NULL REFERENCES plans (id) ON DELETE CASCADE,
  course_id uuid          NOT NULL REFERENCES courses (id) ON DELETE RESTRICT,
  semester  semester_code NOT NULL,
  PRIMARY KEY (plan_id, course_id)
);

-- Scenario.  {xor}: plan_id NULL = the profile's current scenario (at most one); with plan_id = that plan's scenario.
CREATE TABLE scenarios (
  id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                uuid            NOT NULL REFERENCES student_profiles (user_id) ON DELETE CASCADE,
  plan_id                uuid UNIQUE REFERENCES plans (id) ON DELETE CASCADE,
  max_semester_credits   smallint        CHECK (max_semester_credits > 0),
  target_semester_credits smallint       CHECK (target_semester_credits > 0),
  graduation_deadline    semester_code,
  summer_semesters       semester_code[] NOT NULL DEFAULT '{}',
  off_semesters          semester_code[] NOT NULL DEFAULT '{}',
  priorities             text[]          NOT NULL DEFAULT '{}'
);
CREATE UNIQUE INDEX scenarios_one_current_per_user ON scenarios (user_id) WHERE plan_id IS NULL;

-- Assumption ◆ Scenario.  An assumption about a course offering must have a semester.
CREATE TABLE scenario_assumptions (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id uuid            NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
  course_id   uuid            NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
  kind        assumption_kind NOT NULL,
  semester    semester_code,
  CHECK ((kind IN ('offered', 'not_offered')) = (semester IS NOT NULL)),
  UNIQUE NULLS NOT DISTINCT (scenario_id, course_id, kind, semester)
);

-- Pinned course ◆ Scenario
CREATE TABLE scenario_pins (
  scenario_id uuid          NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
  course_id   uuid          NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
  semester    semester_code NOT NULL,
  PRIMARY KEY (scenario_id, course_id)
);

-- Scenario *—* Course ("wants to take")
CREATE TABLE scenario_wanted_courses (
  scenario_id uuid NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
  course_id   uuid NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
  PRIMARY KEY (scenario_id, course_id)
);

COMMIT;
