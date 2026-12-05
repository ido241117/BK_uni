-- Local schema foundation only. Authentication and row-level access are not provided here.
CREATE SCHEMA IF NOT EXISTS pods_student;

CREATE TABLE IF NOT EXISTS pods_student.sync_batch (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id uuid NOT NULL,
  curriculum_version_id uuid REFERENCES pods_catalog.curriculum_version(id),
  source_curriculum_code text,
  info_status text NOT NULL CHECK (info_status IN ('success','failed','not_requested')),
  progress_status text NOT NULL CHECK (progress_status IN ('success','failed','not_requested')),
  grades_status text NOT NULL CHECK (grades_status IN ('success','failed','not_requested')),
  schedule_status text NOT NULL CHECK (schedule_status IN ('success','failed','not_requested')),
  current_semester text,
  identity_status text NOT NULL DEFAULT 'unverified' CHECK (identity_status IN ('unverified','field_mismatch','fields_consistent')),
  sealed boolean NOT NULL DEFAULT false,
  captured_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(id, owner_id),
  UNIQUE(id, owner_id, curriculum_version_id)
);

-- A source group may be unidentified; unknown IDs are not merged by name.
CREATE TABLE IF NOT EXISTS pods_student.progress_group (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  sync_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  source_group_id text,
  source_group_name text,
  source_group_type text,
  FOREIGN KEY(sync_id,owner_id) REFERENCES pods_student.sync_batch(id,owner_id) ON DELETE CASCADE,
  UNIQUE(id,sync_id,owner_id),
  UNIQUE(sync_id,source_group_id)
);

-- Keep the source numbers as primitive JSON values, including unknown and odd flags.
-- One source row is retained even if there is no course code (free elective requirement).
CREATE TABLE IF NOT EXISTS pods_student.progress_row (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  sync_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  group_id uuid NOT NULL,
  source_row_index integer NOT NULL CHECK(source_row_index >= 0),
  course_code text,
  course_name text,
  source_unique_id text,
  source_course_id text,
  source_equivalent_course_id text,
  source_credits jsonb,
  source_pass_flag jsonb,
  source_effective_flag jsonb,
  source_free_elective_flag jsonb,
  source_temporary_flag jsonb,
  source_group_completion_flag jsonb,
  source_group_mandatory_flag jsonb,
  source_required_credits jsonb,
  source_earned_credits jsonb,
  source_required_course_count jsonb,
  source_earned_course_count jsonb,
  FOREIGN KEY(group_id,sync_id,owner_id) REFERENCES pods_student.progress_group(id,sync_id,owner_id) ON DELETE CASCADE,
  UNIQUE(sync_id,source_row_index),
  CHECK(source_credits IS NULL OR jsonb_typeof(source_credits) IN ('string','number','boolean','null')),
  CHECK(source_pass_flag IS NULL OR jsonb_typeof(source_pass_flag) IN ('string','number','boolean','null')),
  CHECK(source_effective_flag IS NULL OR jsonb_typeof(source_effective_flag) IN ('string','number','boolean','null')),
  CHECK(source_free_elective_flag IS NULL OR jsonb_typeof(source_free_elective_flag) IN ('string','number','boolean','null')),
  CHECK(source_temporary_flag IS NULL OR jsonb_typeof(source_temporary_flag) IN ('string','number','boolean','null')),
  CHECK(source_group_completion_flag IS NULL OR jsonb_typeof(source_group_completion_flag) IN ('string','number','boolean','null')),
  CHECK(source_group_mandatory_flag IS NULL OR jsonb_typeof(source_group_mandatory_flag) IN ('string','number','boolean','null')),
  CHECK(source_required_credits IS NULL OR jsonb_typeof(source_required_credits) IN ('string','number','boolean','null')),
  CHECK(source_earned_credits IS NULL OR jsonb_typeof(source_earned_credits) IN ('string','number','boolean','null')),
  CHECK(source_required_course_count IS NULL OR jsonb_typeof(source_required_course_count) IN ('string','number','boolean','null')),
  CHECK(source_earned_course_count IS NULL OR jsonb_typeof(source_earned_course_count) IN ('string','number','boolean','null'))
);

-- A course may have multiple attempts, including improvement or exemption.
CREATE TABLE IF NOT EXISTS pods_student.course_attempt (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  sync_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  source_row_index integer NOT NULL CHECK(source_row_index >= 0),
  course_code text,
  semester_code text,
  source_pass_flag jsonb CHECK(source_pass_flag IS NULL OR jsonb_typeof(source_pass_flag) IN ('string','number','boolean','null')),
  source_grade_letter text,
  source_grade_number jsonb CHECK(source_grade_number IS NULL OR jsonb_typeof(source_grade_number) IN ('string','number','boolean','null')),
  interpreted_result text NOT NULL CHECK(interpreted_result IN ('passed','failed','unknown')),
  FOREIGN KEY(sync_id,owner_id) REFERENCES pods_student.sync_batch(id,owner_id) ON DELETE CASCADE,
  UNIQUE(sync_id,source_row_index)
);

-- Schedule entries are candidates, not proof of complete registration.
CREATE TABLE IF NOT EXISTS pods_student.schedule_course_candidate (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  sync_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  course_code text NOT NULL,
  semester_code text NOT NULL,
  source_row_count integer NOT NULL CHECK(source_row_count > 0),
  FOREIGN KEY(sync_id,owner_id) REFERENCES pods_student.sync_batch(id,owner_id) ON DELETE CASCADE,
  UNIQUE(sync_id,course_code,semester_code)
);

-- A revision may only reference a snapshot of its owner and exact CTĐT version.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='revision_student_sync_same_context'
                 AND conrelid='pods_planning.scenario_revision'::regclass) THEN
    ALTER TABLE pods_planning.scenario_revision ADD CONSTRAINT revision_student_sync_same_context
      FOREIGN KEY(student_sync_id,owner_id,curriculum_version_id)
      REFERENCES pods_student.sync_batch(id,owner_id,curriculum_version_id);
  END IF;
END $$;

-- A sync is built in a transaction, then sealed. Subsequent edits/inserts are
-- rejected; a refresh creates another sync instead of changing an old plan.
CREATE OR REPLACE FUNCTION pods_student.guard_sync_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.sealed THEN
    RAISE EXCEPTION 'A sealed student snapshot cannot be updated' USING ERRCODE='55000';
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS guard_sync_update ON pods_student.sync_batch;
CREATE TRIGGER guard_sync_update BEFORE UPDATE ON pods_student.sync_batch
FOR EACH ROW EXECUTE FUNCTION pods_student.guard_sync_update();

CREATE OR REPLACE FUNCTION pods_student.guard_snapshot_rows() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target_sync uuid; target_owner uuid; batch pods_student.sync_batch%ROWTYPE; expected_status text;
BEGIN
  IF TG_OP = 'DELETE' THEN target_sync := OLD.sync_id; target_owner := OLD.owner_id;
  ELSE target_sync := NEW.sync_id; target_owner := NEW.owner_id; END IF;
  IF TG_OP = 'UPDATE' AND (NEW.sync_id IS DISTINCT FROM OLD.sync_id OR NEW.owner_id IS DISTINCT FROM OLD.owner_id) THEN
    RAISE EXCEPTION 'A snapshot row cannot change owner or sync' USING ERRCODE='55000';
  END IF;
  SELECT * INTO batch FROM pods_student.sync_batch WHERE id=target_sync AND owner_id=target_owner FOR SHARE;
  IF FOUND THEN
    IF batch.sealed THEN RAISE EXCEPTION 'A sealed student snapshot cannot be changed' USING ERRCODE='55000'; END IF;
    IF TG_OP <> 'DELETE' THEN
      CASE TG_TABLE_NAME
        WHEN 'progress_group' THEN expected_status := batch.progress_status;
        WHEN 'progress_row' THEN expected_status := batch.progress_status;
        WHEN 'course_attempt' THEN expected_status := batch.grades_status;
        WHEN 'schedule_course_candidate' THEN expected_status := batch.schedule_status;
        WHEN 'sync_issue' THEN expected_status := NULL;
        ELSE RAISE EXCEPTION 'Unexpected snapshot table';
      END CASE;
      IF expected_status IS NOT NULL AND expected_status <> 'success' THEN
        RAISE EXCEPTION 'Rows require a successful source response' USING ERRCODE='23514';
      END IF;
    END IF;
  END IF;
  IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
  RETURN NEW;
END $$;

DO $$ DECLARE name text; BEGIN
  FOREACH name IN ARRAY ARRAY['progress_group','progress_row','course_attempt','schedule_course_candidate'] LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS guard_snapshot_rows ON pods_student.%I',name);
    EXECUTE format('CREATE TRIGGER guard_snapshot_rows BEFORE INSERT OR UPDATE OR DELETE ON pods_student.%I FOR EACH ROW EXECUTE FUNCTION pods_student.guard_snapshot_rows()',name);
  END LOOP;
END $$;

CREATE OR REPLACE FUNCTION pods_student.guard_revision_sync() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE batch pods_student.sync_batch%ROWTYPE;
BEGIN
  IF NEW.student_sync_id IS NULL THEN RETURN NEW; END IF;
  SELECT * INTO batch FROM pods_student.sync_batch
    WHERE id=NEW.student_sync_id AND owner_id=NEW.owner_id AND curriculum_version_id=NEW.curriculum_version_id FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Snapshot does not match owner and curriculum' USING ERRCODE='23503'; END IF;
  IF NOT batch.sealed THEN RAISE EXCEPTION 'Snapshot must be sealed' USING ERRCODE='23514'; END IF;
  IF batch.identity_status='field_mismatch' THEN RAISE EXCEPTION 'Snapshot has a source identity mismatch' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS guard_revision_sync ON pods_planning.scenario_revision;
CREATE TRIGGER guard_revision_sync BEFORE INSERT ON pods_planning.scenario_revision
FOR EACH ROW EXECUTE FUNCTION pods_student.guard_revision_sync();

CREATE INDEX IF NOT EXISTS sync_batch_owner_idx ON pods_student.sync_batch(owner_id,captured_at);
CREATE INDEX IF NOT EXISTS progress_group_sync_idx ON pods_student.progress_group(sync_id);
CREATE INDEX IF NOT EXISTS progress_row_group_idx ON pods_student.progress_row(group_id);
CREATE INDEX IF NOT EXISTS course_attempt_sync_idx ON pods_student.course_attempt(sync_id,course_code);
