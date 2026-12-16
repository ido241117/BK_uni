import { ConflictException } from '@nestjs/common';
import { createHash, randomUUID } from 'crypto';
import { EntityManager, In } from 'typeorm';
import { Course } from '../course/entities/course.entity';
import { StudentProfile } from '../student/entities/student-profile.entity';
import { StudentPlannerSettings } from '../student/entities/student-planner-settings.entity';
import { check, Draft, Json, list, parsePlan, parseScenario, Relations, Saved } from './roadmap.codec';
import {
  Plan,
  PlanCourse,
  Scenario,
  ScenarioAssumption,
  ScenarioPin,
  ScenarioWantedCourse,
} from './roadmap.entities';

type Metadata = {
  format: 'roadmap-v1';
  revision: string;
  ui: Json;
  current: Draft['extra'];
  plans: { dbId: string; fingerprint: string; scenario: Draft['extra']; meta: Saved['meta'] }[];
};
// Fingerprint relational contents only. Renaming or starring a plan should leave child rows intact.
function fingerprint(p: Saved) {
  const { fields, pins, wanted, assumptions } = p.scenario;
  return createHash('sha256')
    .update(JSON.stringify([p.assignments, fields, pins, wanted, assumptions]))
    .digest('hex');
}
function metadata(settings?: Json) {
  return settings?.format === 'roadmap-v1' ? (settings as Metadata) : null;
}
function conflict(): never {
  throw new ConflictException('Lộ trình đã thay đổi hoặc thiếu dữ liệu. Tải lại trước khi lưu.');
}

async function readRelations(m: EntityManager, plans: Plan[], scenarios: Scenario[]): Promise<Relations> {
  const scenario_id = In(scenarios.map((s) => s.id));
  return {
    courses: plans.length ? await m.findBy(PlanCourse, { plan_id: In(plans.map((p) => p.id)) }) : [],
    pins: await m.findBy(ScenarioPin, { scenario_id }),
    assumptions: await m.findBy(ScenarioAssumption, { scenario_id }),
    wanted: await m.findBy(ScenarioWantedCourse, { scenario_id }),
  };
}

export async function readRoadmap(m: EntityManager, user_id: string) {
  const row = await m.findOneBy(StudentPlannerSettings, { user_id });
  const data = metadata(row?.settings);
  if (!data) return { settings: row?.settings ?? null };
  const plans = await m.findBy(Plan, { user_id });
  const scenarios = await m.findBy(Scenario, { user_id });
  const rel = await readRelations(m, plans, scenarios);
  const ids = [
    ...new Set([...rel.courses, ...rel.pins, ...rel.assumptions, ...rel.wanted].map((a) => a.course_id)),
  ];
  const codes = new Map((ids.length ? await m.findBy(Course, { id: In(ids) }) : []).map((c) => [c.id, c.code]));
  function restore(plan_id: string | null, extra: Draft['extra']) {
    const s = scenarios.find((s) => s.plan_id === plan_id) ?? conflict();
    const { disabled, ...rest } = extra;
    const priorities = s.priorities.map((id) => ({ id, on: true }));
    for (const p of disabled) priorities.splice(p.index, 0, { id: p.id, on: false });
    const relevant = <T extends { scenario_id: string }>(all: T[]) => all.filter((a) => a.scenario_id === s.id);
    const placed = (a: { course_id: string; semester: number | null }) => ({
      course_code: codes.get(a.course_id),
      semester_code: String(a.semester),
    });
    const assumptions = relevant(rel.assumptions);
    return {
      ...rest,
      priorities,
      ...(s.graduation_deadline ? { graduateBy: String(s.graduation_deadline) } : {}),
      ...(s.max_semester_credits ? { maxCredits: s.max_semester_credits } : {}),
      ...(s.target_semester_credits ? { targetCredits: s.target_semester_credits } : {}),
      summers: s.summer_semesters.map(String),
      skipped: s.off_semesters.map(String),
      locked: relevant(rel.pins).map(placed),
      wanted: relevant(rel.wanted).map((a) => codes.get(a.course_id)),
      results: Object.fromEntries(
        assumptions
          .filter((a) => a.semester === null)
          .map((a) => [codes.get(a.course_id)!, a.kind === 'will_pass' ? 'pass' : 'fail']),
      ),
      offered: assumptions.filter((a) => a.kind === 'offered').map(placed),
      notOffered: assumptions.filter((a) => a.kind === 'not_offered').map(placed),
    };
  }
  if (plans.length !== data.plans.length) conflict();
  const saved = data.plans.map(({ dbId, meta, scenario }) => {
    const p = plans.find((p) => p.id === dbId) ?? conflict();
    const assignments = rel.courses.filter((c) => c.plan_id === p.id);
    const terms = meta.terms.map((t) => {
      const courses: Json[] = [];
      for (const item of t.items) {
        if (item.display) courses.push(item.display);
        else {
          const assignment = assignments.find((a) => codes.get(a.course_id) === item.key);
          if (assignment && String(assignment.semester) === t.semester_code)
            courses.push({ ...item.info, code: codes.get(assignment.course_id) });
        }
      }
      return { ...t.rest, semester_code: t.semester_code, courses };
    });
    if (
      assignments.some(
        (a) =>
          !terms.some(
            (t) =>
              t.semester_code === String(a.semester) && t.courses.some((c) => c.code === codes.get(a.course_id)),
          ),
      )
    )
      conflict();
    return {
      ...meta.extra,
      id: meta.id,
      name: p.name,
      starred: p.is_baseline,
      savedAt: p.created_at.toISOString(),
      scenario: restore(p.id, scenario),
      result: { ...meta.details, semesters: terms },
    };
  });
  return {
    settings: { ...data.ui, scenario: restore(null, data.current), plans: saved },
    revision: data.revision,
  };
}

export async function writeRoadmap(m: EntityManager, user_id: string, settings: Json, revision?: string) {
  check(Buffer.byteLength(JSON.stringify(settings)) <= 200000, 'Cài đặt vượt quá 200 KB.');
  const { scenario, plans, ...ui } = settings;
  const current = parseScenario(scenario);
  const saved = list(plans).map(parsePlan);
  check(Array.isArray(plans) && saved.length <= 10, 'Chỉ lưu tối đa 10 kế hoạch.');
  check(new Set(saved.map((p) => p.id)).size === saved.length);
  check(new Set(saved.map((p) => p.name)).size === saved.length, 'Tên kế hoạch đã tồn tại.');
  check(saved.filter((p) => p.starred).length <= 1, 'Chỉ được chọn một kế hoạch làm mốc.');
  const profile = await m.findOne(StudentProfile, { where: { user_id }, lock: { mode: 'pessimistic_write' } });
  check(profile, 'Hãy chọn chương trình đào tạo trước khi lưu.');
  const previous = metadata((await m.findOneBy(StudentPlannerSettings, { user_id }))?.settings);
  if (previous?.revision !== revision) conflict();
  const existing = await m.findBy(Plan, { user_id });
  const scenarios = await m.findBy(Scenario, { user_id });
  if (
    existing.length !== (previous?.plans.length ?? 0) ||
    existing.some((p) => !previous?.plans.some((old) => old.dbId === p.id)) ||
    scenarios.length !== (previous ? existing.length + 1 : 0) ||
    existing.some((p) => !scenarios.some((s) => s.plan_id === p.id))
  )
    conflict();

  const keys = new Set<string>();
  for (const s of [current, ...saved.map((p) => p.scenario)]) {
    for (const item of [...s.assumptions, ...s.pins]) keys.add(item.code);
    for (const key of s.wanted) keys.add(key);
  }
  for (const p of saved) for (const a of p.assignments) keys.add(a.code);
  const courses = keys.size ? await m.findBy(Course, { code: In([...keys]) }) : [];
  const ids = new Map(courses.map((c) => [c.code, c.id]));
  check(ids.size === keys.size, 'Có mã môn chưa có trong danh mục. Dữ liệu cũ vẫn được giữ.');

  async function persistScenario(s: Draft, plan_id: string | null) {
    const old = scenarios.find((row) => row.plan_id === plan_id);
    const scenario_id = old?.id ?? randomUUID();
    if (old) {
      await m.update(Scenario, { id: scenario_id, user_id }, s.fields);
      await m.delete(ScenarioAssumption, { scenario_id });
      await m.delete(ScenarioPin, { scenario_id });
      await m.delete(ScenarioWantedCourse, { scenario_id });
    } else await m.insert(Scenario, { id: scenario_id, user_id, plan_id, ...s.fields });
    if (s.assumptions.length)
      await m.insert(
        ScenarioAssumption,
        s.assumptions.map(({ code, ...a }) => ({
          ...a,
          scenario_id,
          course_id: ids.get(code)!,
        })),
      );
    if (s.pins.length)
      await m.insert(
        ScenarioPin,
        s.pins.map((a) => ({ scenario_id, course_id: ids.get(a.code)!, semester: a.semester })),
      );
    if (s.wanted.length)
      await m.insert(
        ScenarioWantedCourse,
        s.wanted.map((code) => ({ scenario_id, course_id: ids.get(code)! })),
      );
  }

  const data: Metadata = { format: 'roadmap-v1', revision: randomUUID(), ui, current: current.extra, plans: [] };
  // IDs supplied by the page are opaque local keys. Database IDs come only from this user's rows.
  for (const old of previous?.plans ?? []) {
    const next = saved.find((p) => p.id === old.meta.id);
    if (!next)
      await m.delete(Plan, { user_id, id: old.dbId }); // schema cascades the plan snapshot
    else {
      const before = existing.find((p) => p.id === old.dbId)!;
      if (before.name !== next.name || (before.is_baseline && !next.starred))
        await m.update(Plan, { id: old.dbId, user_id }, { name: randomUUID(), is_baseline: false });
    }
  }
  await persistScenario(current, null);
  for (const p of saved) {
    const old = previous?.plans.find((entry) => entry.meta.id === p.id);
    const id = old?.dbId ?? randomUUID();
    const changes = { name: p.name, is_baseline: p.starred };
    const digest = fingerprint(p);
    data.plans.push({ dbId: id, fingerprint: digest, scenario: p.scenario.extra, meta: p.meta });
    if (old) {
      const before = existing.find((row) => row.id === id)!;
      if (before.name !== p.name || before.is_baseline !== p.starred)
        await m.update(Plan, { id, user_id }, changes);
      if (old.fingerprint === digest) continue;
      await m.delete(PlanCourse, { plan_id: id });
    } else await m.insert(Plan, { id, user_id, created_at: p.created, ...changes });
    if (p.assignments.length)
      await m.insert(
        PlanCourse,
        p.assignments.map((a) => ({
          plan_id: id,
          course_id: ids.get(a.code)!,
          semester: a.semester,
        })),
      );
    await persistScenario(p.scenario, id);
  }
  await m.upsert(StudentPlannerSettings, { user_id, settings: data as never }, ['user_id']);
  return { settings, revision: data.revision };
}
