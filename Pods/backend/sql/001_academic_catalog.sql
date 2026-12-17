-- Pods application catalog. Source snapshots remain separately in pods_academic_source.
CREATE SCHEMA IF NOT EXISTS pods_catalog;

CREATE TABLE IF NOT EXISTS pods_catalog.curriculum (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_code text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS pods_catalog.curriculum_version (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  curriculum_id uuid NOT NULL REFERENCES pods_catalog.curriculum(id),
  source_batch_id bigint NOT NULL REFERENCES pods_academic_source.import_batch(id),
  source_record_id uuid NOT NULL,
  source_version text,
  name text NOT NULL,
  cohort integer,
  total_credits numeric,
  verification_status text NOT NULL DEFAULT 'unverified',
  source_payload jsonb NOT NULL,
  UNIQUE (source_batch_id, source_record_id),
  UNIQUE (curriculum_id, source_batch_id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.course (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code text NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS pods_catalog.curriculum_course (
  version_id uuid NOT NULL REFERENCES pods_catalog.curriculum_version(id),
  course_id uuid NOT NULL REFERENCES pods_catalog.course(id),
  source_record_id uuid NOT NULL,
  name text,
  credits numeric,
  recommended_year integer,
  recommended_term integer,
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id, course_id),
  UNIQUE(version_id, source_record_id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.specialization (
  version_id uuid NOT NULL REFERENCES pods_catalog.curriculum_version(id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  source_record_id uuid NOT NULL,
  code text,
  name text,
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id,id), UNIQUE(version_id,source_record_id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.requirement_group (
  version_id uuid NOT NULL REFERENCES pods_catalog.curriculum_version(id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  source_record_id uuid NOT NULL,
  parent_id uuid,
  specialization_id uuid,
  name text,
  source_kind text,
  source_pool_scope text,
  required_count numeric,
  required_credits numeric,
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id,id), UNIQUE(version_id,source_record_id),
  FOREIGN KEY(version_id,parent_id) REFERENCES pods_catalog.requirement_group(version_id,id) DEFERRABLE INITIALLY DEFERRED,
  FOREIGN KEY(version_id,specialization_id) REFERENCES pods_catalog.specialization(version_id,id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.group_course (
  version_id uuid NOT NULL,
  group_id uuid NOT NULL,
  course_id uuid NOT NULL,
  source_record_id uuid NOT NULL,
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id,group_id,course_id),
  FOREIGN KEY(version_id,group_id) REFERENCES pods_catalog.requirement_group(version_id,id),
  FOREIGN KEY(version_id,course_id) REFERENCES pods_catalog.curriculum_course(version_id,course_id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.course_relation (
  version_id uuid NOT NULL,
  course_id uuid NOT NULL,
  related_course_id uuid NOT NULL,
  source_relation_type text NOT NULL,
  source_record_id uuid NOT NULL,
  verification_status text NOT NULL DEFAULT 'unverified',
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id,course_id,related_course_id,source_relation_type),
  CHECK(course_id <> related_course_id),
  FOREIGN KEY(version_id,course_id) REFERENCES pods_catalog.curriculum_course(version_id,course_id),
  FOREIGN KEY(version_id,related_course_id) REFERENCES pods_catalog.curriculum_course(version_id,course_id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.requirement (
  version_id uuid NOT NULL REFERENCES pods_catalog.curriculum_version(id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  source_record_id uuid NOT NULL,
  name text,
  detail text,
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id,id), UNIQUE(version_id,source_record_id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.category (
  version_id uuid NOT NULL REFERENCES pods_catalog.curriculum_version(id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  source_record_id uuid NOT NULL,
  name text,
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id,id), UNIQUE(version_id,source_record_id)
);
CREATE TABLE IF NOT EXISTS pods_catalog.category_course (
  version_id uuid NOT NULL,
  category_id uuid NOT NULL,
  course_id uuid NOT NULL,
  source_record_id uuid NOT NULL,
  source_payload jsonb NOT NULL,
  PRIMARY KEY(version_id,category_id,course_id),
  FOREIGN KEY(version_id,category_id) REFERENCES pods_catalog.category(version_id,id),
  FOREIGN KEY(version_id,course_id) REFERENCES pods_catalog.curriculum_course(version_id,course_id)
);
