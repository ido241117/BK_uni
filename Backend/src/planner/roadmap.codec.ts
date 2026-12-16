import { BadRequestException } from '@nestjs/common';
import { PlanCourse, ScenarioAssumption, ScenarioPin, ScenarioWantedCourse } from './roadmap.entities';

export type Json = Record<string, unknown>;
export function check(ok: unknown, message = 'Dữ liệu lộ trình không hợp lệ.'): asserts ok {
  if (!ok) throw new BadRequestException(message);
}
export function object(value: unknown): Json {
  check(value && typeof value === 'object' && !Array.isArray(value));
  return value as Json;
}
export function list(value: unknown = []): unknown[] {
  check(Array.isArray(value));
  return value;
}
function code(v: unknown) {
  check(typeof v === 'string' && v.length && v.length <= 20, 'Mã môn không hợp lệ.');
  return v;
}
function semester(v: unknown) {
  check(typeof v === 'string' && /^[1-9]\d[123]$/.test(v), 'Học kỳ phải có dạng YYK, ví dụ 262.');
  return Number(v);
}
function credits(v: unknown) {
  if (v == null) return null;
  check(typeof v === 'number' && Number.isInteger(v) && v > 0 && v <= 32767);
  return v;
}
function unique<T>(values: T[]) {
  check(new Set(values).size === values.length, 'Trùng môn hoặc học kỳ trong kịch bản.');
  return values;
}
export function parseScenario(input: unknown) {
  const {
    graduateBy,
    summers,
    skipped,
    priorities,
    locked,
    wanted,
    results,
    offered,
    notOffered,
    maxCredits,
    targetCredits,
    ...extra
  } = object(input);
  function placements(v: unknown) {
    return list(v).map((item) => {
      const row = object(item);
      return { code: code(row.course_code), semester: semester(row.semester_code) };
    });
  }
  const pins = placements(locked);
  unique(pins.map((p) => p.code));
  const assumptions: { code: string; kind: ScenarioAssumption['kind']; semester: number | null }[] = [];
  for (const [key, value] of Object.entries(object(results ?? {}))) {
    check(value === 'pass' || value === 'fail');
    assumptions.push({ code: code(key), kind: value === 'pass' ? 'will_pass' : 'will_fail', semester: null });
  }
  for (const item of placements(offered)) assumptions.push({ ...item, kind: 'offered' });
  for (const item of placements(notOffered)) assumptions.push({ ...item, kind: 'not_offered' });
  unique(assumptions.map((a) => JSON.stringify([a.code, a.semester])));
  const priorityItems = list(priorities).map((v) => {
    const { id, on } = object(v);
    check(typeof id === 'string' && /^[A-Za-z0-9_]+$/.test(id) && typeof on === 'boolean');
    return { id, on };
  });
  unique(priorityItems.map((p) => p.id));
  return {
    fields: {
      graduation_deadline: graduateBy ? semester(graduateBy) : null,
      summer_semesters: unique(list(summers).map(semester)),
      off_semesters: unique(list(skipped).map(semester)),
      priorities: priorityItems.filter((p) => p.on).map((p) => p.id),
      max_semester_credits: credits(maxCredits),
      target_semester_credits: credits(targetCredits),
    },
    pins,
    assumptions,
    wanted: unique(list(wanted).map(code)),
    // Disabled entries keep their display position even when absent from the solver's order.
    extra: { ...extra, disabled: priorityItems.flatMap((p, index) => (p.on ? [] : [{ index, id: p.id }])) },
  };
}

export function parsePlan(value: unknown) {
  const { id, name, savedAt, starred, scenario, result, ...extra } = object(value);
  check(typeof id === 'string' && id.length && id.length <= 128);
  check(typeof name === 'string' && name.trim() && name.trim().length <= 120, 'Tên kế hoạch không hợp lệ.');
  check(typeof savedAt === 'string' && Number.isFinite(Date.parse(savedAt)));
  check(typeof starred === 'boolean');
  const { semesters, ...details } = object(result);
  check(Array.isArray(semesters));
  const assignments: { code: string; semester: number }[] = [];
  const terms = semesters.map((t) => {
    const { courses, semester_code, ...rest } = object(t);
    const term = semester(semester_code);
    check(Array.isArray(courses));
    const items = courses.map((c) => {
      const { code: raw, ...info } = object(c);
      // One plan_courses row per completed course. Failed attempts and placeholder slots
      // are display-only, just as in Frontend/.../whatIf.ts planOf().
      if (info.assumed_fail || info.reason === 'free_elective') return { display: object(c) };
      const key = code(raw);
      assignments.push({ code: key, semester: term });
      return { key, info };
    });
    return { semester_code: String(term), rest, items };
  });
  unique(assignments.map((a) => a.code));
  return {
    id,
    name: name.trim(),
    created: new Date(savedAt),
    starred,
    scenario: parseScenario(scenario),
    assignments,
    meta: { id, extra, details, terms },
  };
}
export type Draft = ReturnType<typeof parseScenario>;
export type Saved = ReturnType<typeof parsePlan>;
export type Relations = {
  courses: PlanCourse[];
  pins: ScenarioPin[];
  assumptions: ScenarioAssumption[];
  wanted: ScenarioWantedCourse[];
};
