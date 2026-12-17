-- Local foundation only: authentication and database access control are not yet implemented.
CREATE SCHEMA IF NOT EXISTS pods_planning;

CREATE TABLE IF NOT EXISTS pods_planning.scenario (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id uuid NOT NULL,
  title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, owner_id)
);

-- Each change creates another revision; input stays tied to the version it used.
CREATE TABLE IF NOT EXISTS pods_planning.scenario_revision (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  revision_number integer NOT NULL CHECK (revision_number > 0),
  curriculum_version_id uuid NOT NULL REFERENCES pods_catalog.curriculum_version(id),
  student_sync_id uuid, -- reserved until Pods has its own authenticated sync table
  contract_version text NOT NULL,
  scenario_data jsonb NOT NULL CHECK (jsonb_typeof(scenario_data) = 'object'),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (scenario_id, owner_id) REFERENCES pods_planning.scenario(id, owner_id) ON DELETE CASCADE,
  UNIQUE (scenario_id, revision_number),
  UNIQUE (id, owner_id)
);

-- Insert a completed run only; a timeout and an infeasible result remain distinct.
CREATE TABLE IF NOT EXISTS pods_planning.solve_run (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  revision_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  solver_name text NOT NULL,
  solver_version text NOT NULL,
  result_status text NOT NULL CHECK (result_status IN ('feasible', 'optimal', 'infeasible', 'timeout', 'error', 'unknown')),
  result_data jsonb NOT NULL CHECK (jsonb_typeof(result_data) = 'object'),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (revision_id, owner_id) REFERENCES pods_planning.scenario_revision(id, owner_id) ON DELETE CASCADE
);

-- Append-only snapshots keep existing results reproducible as scenarios change.
CREATE OR REPLACE FUNCTION pods_planning.reject_snapshot_update() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Planning snapshots are immutable' USING ERRCODE = '55000';
END;
$$;
DROP TRIGGER IF EXISTS prevent_revision_update ON pods_planning.scenario_revision;
CREATE TRIGGER prevent_revision_update BEFORE UPDATE ON pods_planning.scenario_revision
FOR EACH ROW EXECUTE FUNCTION pods_planning.reject_snapshot_update();
DROP TRIGGER IF EXISTS prevent_solve_run_update ON pods_planning.solve_run;
CREATE TRIGGER prevent_solve_run_update BEFORE UPDATE ON pods_planning.solve_run
FOR EACH ROW EXECUTE FUNCTION pods_planning.reject_snapshot_update();

CREATE INDEX IF NOT EXISTS scenario_owner_idx ON pods_planning.scenario(owner_id, created_at);
CREATE INDEX IF NOT EXISTS revision_scenario_idx ON pods_planning.scenario_revision(scenario_id, revision_number);
CREATE INDEX IF NOT EXISTS solve_run_revision_idx ON pods_planning.solve_run(revision_id, created_at);
