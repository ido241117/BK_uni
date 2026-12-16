import { BadRequestException } from '@nestjs/common';
import { z } from 'zod';
import { CourseRelationType } from './enum/course-relation-type';
import { findMandatoryCycle } from './relation-cycle';

const code = (length: number) => z.string().trim().min(1).max(length).regex(/^[A-Z0-9][A-Z0-9_-]*$/);
const courseCode = code(20);
const specializationCode = z.string().trim().min(1).max(40).regex(/^[^\p{Cc}]+$/u);
const text = z.string().trim().min(1).max(255);
const integer = (min: number, max = 32767) => z.number().int().min(min).max(max);
const demand = integer(1).nullable().default(null);
const codes = z.array(courseCode).max(2000);
const conditionCodes = new Set(['CC_GDTC', 'CC_GDQP', 'DIEUKIEN_TOTNGHIEP']);

export const curriculumFileSchema = z.strictObject({
  format: z.literal('bkuni.curriculum'),
  format_version: z.literal(1),
  curriculum: z.strictObject({
    code: code(40), name: text, cohort: integer(2000, 2100), duration_years: integer(1, 8),
    min_semester_credits: integer(0), max_semester_credits: integer(0),
    specialization_required: z.boolean().default(false),
  }),
  courses: z.array(z.strictObject({
    code: courseCode, name: text, credits: integer(0),
    recommended_year: integer(1, 8).nullable().default(null),
    recommended_term: integer(1, 2).nullable().default(null),
  })).min(1).max(2000),
  knowledge_blocks: z.array(z.strictObject({
    code: z.string().trim().regex(/^[A-Z0-9_]{1,40}$/), name: text, course_codes: codes,
  })).max(500),
  specializations: z.array(z.strictObject({ code: specializationCode, name: text })).max(100),
  elective_groups: z.array(z.strictObject({
    name: text, scope: z.enum(['listed', 'any']), required_count: demand, required_credits: demand,
    specialization_code: specializationCode.nullable().default(null), parent_group: text.nullable().default(null),
    course_codes: codes,
  })).max(500),
  relations: z.array(z.strictObject({
    course_code: courseCode, related_course_code: courseCode, type: z.enum(CourseRelationType),
  })).max(8000),
});
export type CurriculumFile = z.infer<typeof curriculumFileSchema>;

export function parseCurriculumFile(input: unknown): CurriculumFile {
  const parsed = curriculumFileSchema.safeParse(input);
  if (!parsed.success) {
    throw new BadRequestException(parsed.error.issues.map(issue => issue.path.join('.') + ': ' + issue.message));
  }
  const file = parsed.data;
  const errors: string[] = [];
  if (file.curriculum.min_semester_credits > file.curriculum.max_semester_credits) {
    errors.push('curriculum: tín chỉ tối thiểu vượt quá tối đa.');
  }
  if (file.curriculum.specialization_required && !file.specializations.length) {
    errors.push('specializations: cần ít nhất một chuyên ngành.');
  }
  const courses = new Map(file.courses.map(course => [course.code, course]));
  const specs = new Set(file.specializations.map(spec => spec.code));
  const groups = new Map(file.elective_groups.map(group => [group.name, group]));
  function unique(keys: string[], field: string) {
    if (new Set(keys).size !== keys.length) errors.push(field + ': có giá trị bị trùng.');
  }
  function checkMembers(members: string[], field: string) {
    unique(members, field);
    for (const member of members) if (!courses.has(member)) errors.push(field + ': môn ' + member + ' không thuộc CTĐT.');
  }
  unique(file.courses.map(course => course.code), 'courses');
  unique(file.specializations.map(spec => spec.code), 'specializations');
  unique(file.knowledge_blocks.map(block => block.name), 'knowledge_blocks');
  unique(file.elective_groups.map(group => group.name), 'elective_groups');
  unique(file.relations.map(edge => [edge.course_code, edge.related_course_code, edge.type].join(':')), 'relations');
  for (const course of file.courses) {
    if ((course.recommended_year === null) !== (course.recommended_term === null)
      || (course.recommended_year !== null && course.recommended_year > file.curriculum.duration_years)) {
      errors.push('courses.' + course.code + ': năm và kỳ khuyến nghị không hợp lệ.');
    }
  }
  for (const block of file.knowledge_blocks) {
    const field = 'knowledge_blocks.' + block.name;
    checkMembers(block.course_codes, field);
    if (conditionCodes.has(block.code)) {
      for (const member of block.course_codes) {
        if (courses.get(member)?.credits) errors.push(field + ': ' + member + ' phải có 0 tín chỉ.');
      }
    }
  }
  const rootOwners = new Map<string, string>();
  const specializedOwners = new Map<string, string>();
  for (const group of file.elective_groups) {
    const field = 'elective_groups.' + group.name;
    checkMembers(group.course_codes, field);
    if ((group.required_count === null && group.required_credits === null)
      || (group.scope === 'any' && (group.course_codes.length || group.required_count !== null))) {
      errors.push(field + ': yêu cầu nhóm hoặc phạm vi any không hợp lệ.');
    }
    if (group.scope === 'listed' && (!group.course_codes.length
      || (group.required_count ?? 0) > group.course_codes.length
      || (group.required_credits ?? 0) > group.course_codes.reduce((sum, member) => sum + (courses.get(member)?.credits ?? 0), 0))) {
      errors.push(field + ': không đủ môn hoặc tín chỉ để thỏa yêu cầu nhóm.');
    }
    if (group.parent_group === null && group.specialization_code === null) {
      for (const member of group.course_codes) {
        if (rootOwners.has(member)) errors.push(field + ': môn ' + member + ' đã thuộc nhóm gốc ' + rootOwners.get(member) + '.');
        rootOwners.set(member, group.name);
      }
      continue;
    }
    const parent = group.parent_group && groups.get(group.parent_group);
    if (!group.specialization_code || !specs.has(group.specialization_code)
      || !parent || parent.parent_group || parent.specialization_code || parent.scope !== 'listed'
      || group.scope !== 'listed' || group.course_codes.some(member => !parent.course_codes.includes(member))) {
      errors.push(field + ': nhóm con phải thuộc một chuyên ngành có trong tệp và thu hẹp một nhóm listed gốc.');
    }
    for (const member of group.course_codes) {
      const key = group.specialization_code + ':' + member;
      if (specializedOwners.has(key)) errors.push(field + ': môn ' + member + ' đã thuộc nhóm con cùng chuyên ngành.');
      specializedOwners.set(key, group.name);
    }
  }
  for (const edge of file.relations) {
    if (edge.course_code === edge.related_course_code || !courses.has(edge.course_code) || !courses.has(edge.related_course_code)) {
      errors.push('relations: quan hệ không hợp lệ giữa ' + edge.course_code + ' và ' + edge.related_course_code + '.');
    }
  }
  const cycle = findMandatoryCycle(file.relations);
  if (cycle) errors.push('relations: chu trình ràng buộc học trước qua ' + cycle.course_code + ' → ' + cycle.related_course_code + '.');
  if (errors.length) throw new BadRequestException(errors);
  return file;
}
