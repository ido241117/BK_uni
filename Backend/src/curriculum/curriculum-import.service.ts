import { BadRequestException, ConflictException, Injectable } from '@nestjs/common';
import { createHash } from 'node:crypto';
import { DataSource, EntityManager, In } from 'typeorm';
import { Course } from '../course/entities/course.entity';
import { StudentCourseResult } from '../student/entities/student-course-result.entity';
import { StudentProfile } from '../student/entities/student-profile.entity';
import { CurriculumFile, parseCurriculumFile } from './curriculum-format';
import { CourseCategoryMember } from './entities/course-category-member.entity';
import { CourseCategory } from './entities/course-category.entity';
import { CourseGroupMember } from './entities/course-group-member.entity';
import { CourseGroup } from './entities/course-group.entity';
import { CourseRelation } from './entities/course-relation.entity';
import { CurriculumCourse } from './entities/curriculum-course.entity';
import { CurriculumSpecialization } from './entities/curriculum-specialization.entity';
import { Curriculum } from './entities/curriculum.entity';
import { CourseGroupScope } from './enum/course-group-scope';

type Rows = Record<string, Map<string, string>>;
const relationKey = (course: string, related: string, type: string) => [course, related, type].join(':');
const serialize = (value: unknown) => JSON.stringify(value);
const rowMap = (entries: [string, unknown][]) => new Map(entries.map(([key, values]) => [key, serialize(values)]));
const sorted = (values: string[]) => [...values].sort();
const groupValues = (item: CurriculumFile['elective_groups'][number]) => [
  item.scope, item.required_count, item.required_credits, item.specialization_code, item.parent_group, sorted(item.course_codes),
];

function curriculumValues(item: CurriculumFile['curriculum']) {
  return [item.name, item.cohort, item.duration_years, item.min_semester_credits,
    item.max_semester_credits, item.specialization_required];
}

function compare(before: Rows, after: Rows) {
  return Object.fromEntries(Object.entries(after).map(([section, next]) => {
    const old = before[section];
    return [section, {
      added: sorted([...next.keys()].filter(key => !old.has(key))),
      changed: sorted([...next.keys()].filter(key => old.has(key) && old.get(key) !== next.get(key))),
      removed: sorted([...old.keys()].filter(key => !next.has(key))),
    }];
  }));
}

@Injectable()
export class CurriculumImportService {
  constructor(private readonly db: DataSource) {}

  async preview(input: unknown) {
    const file = parseCurriculumFile(input);
    return this.db.transaction('REPEATABLE READ', async manager => (await this.review(manager, file)).preview);
  }

  async import(input: unknown, revision: unknown) {
    const file = parseCurriculumFile(input);
    if (typeof revision !== 'string' || !/^[a-f0-9]{64}$/.test(revision)) {
      throw new BadRequestException('Hãy xem trước tệp để nhận mã xác nhận.');
    }
    return this.db.transaction('SERIALIZABLE', async manager => {
      await manager.query('SELECT pg_advisory_xact_lock($1)', [7420002]);
      const state = await this.review(manager, file);
      if (state.preview.revision !== revision) {
        throw new ConflictException('Dữ liệu hoặc nội dung tệp đã thay đổi. Hãy xem trước lại.');
      }
      if (Object.values(state.preview.changes).some(section => section.added.length || section.changed.length || section.removed.length)) {
        await this.apply(manager, file, state);
      }
      return state.preview;
    });
  }

  private async review(manager: EntityManager, file: CurriculumFile) {
    const curriculum = await manager.findOneBy(Curriculum, { code: file.curriculum.code });
    const lookup = { curriculum_id: curriculum?.id };
    const courses = await manager.findBy(Course, { code: In(file.courses.map(course => course.code)) });
    const catalogue = new Map(courses.map(course => [course.code, course]));
    const catalogueErrors: string[] = [];
    const warnings: string[] = [];
    for (const item of file.courses) {
      const course = catalogue.get(item.code);
      if (!course) continue;
      if (course.credits !== item.credits) catalogueErrors.push('courses.' + item.code + ': số tín chỉ khác danh mục dùng chung.');
      if (course.name !== item.name) warnings.push(item.code + ': giữ tên đang có trong danh mục dùng chung.');
    }
    if (catalogueErrors.length) throw new BadRequestException(catalogueErrors);
    const assignments = curriculum ? await manager.find(CurriculumCourse, { where: lookup, relations: { course: true } }) : [];
    const blocks = curriculum ? await manager.findBy(CourseCategory, lookup) : [];
    const blockMembers = curriculum ? await manager.findBy(CourseCategoryMember, lookup) : [];
    const specs = curriculum ? await manager.findBy(CurriculumSpecialization, lookup) : [];
    const groups = curriculum ? await manager.findBy(CourseGroup, lookup) : [];
    const groupMembers = curriculum ? await manager.findBy(CourseGroupMember, lookup) : [];
    const relations = curriculum ? await manager.findBy(CourseRelation, lookup) : [];
    if (new Set(groups.map(group => group.name)).size !== groups.length) {
      throw new ConflictException('CTĐT có tên nhóm lựa chọn trùng. Hãy sửa tên trước khi nhập.');
    }
    const assignmentCodes = new Map(assignments.map(row => [row.course_id, row.course.code]));
    const specCodes = new Map(specs.map(row => [row.id, row.code]));
    const groupNames = new Map(groups.map(row => [row.id, row.name]));
    const members = (ids: string[]) => sorted(ids.map(id => assignmentCodes.get(id)!));
    const before: Rows = {
      curriculum: rowMap(curriculum ? [[curriculum.code, curriculumValues(curriculum)]] : []),
      courses: rowMap(assignments.map(row => [row.course.code, [row.recommended_year, row.recommended_term]])),
      knowledge_blocks: rowMap(blocks.map(block => [block.name, [
        block.code, members(blockMembers.filter(member => member.category_id === block.id).map(member => member.course_id)),
      ]])),
      specializations: rowMap(specs.map(spec => [spec.code, spec.name])),
      elective_groups: rowMap(groups.map(group => [group.name, [
        group.pool_scope, group.required_count, group.required_credits,
        specCodes.get(group.specialization_id ?? '') ?? null, groupNames.get(group.parent_group_id ?? '') ?? null,
        members(groupMembers.filter(member => member.group_id === group.id).map(member => member.course_id)),
      ]])),
      relations: rowMap(relations.map(row => [
        relationKey(assignmentCodes.get(row.course_id)!, assignmentCodes.get(row.related_course_id)!, row.type), true,
      ])),
      catalog: rowMap(courses.map(course => [course.code, [course.name, course.credits]])),
    };
    const after: Rows = {
      curriculum: rowMap([[file.curriculum.code, curriculumValues(file.curriculum)]]),
      courses: rowMap(file.courses.map(item => [item.code, [item.recommended_year, item.recommended_term]])),
      knowledge_blocks: rowMap(file.knowledge_blocks.map(item => [item.name, [item.code, sorted(item.course_codes)]])),
      specializations: rowMap(file.specializations.map(item => [item.code, item.name])),
      elective_groups: rowMap(file.elective_groups.map(item => [item.name, groupValues(item)])),
      relations: rowMap(file.relations.map(item => [relationKey(item.course_code, item.related_course_code, item.type), true])),
      catalog: rowMap(file.courses.map(item => [item.code, [catalogue.get(item.code)?.name ?? item.name, item.credits]])),
    };
    const changes = compare(before, after);
    const removed = assignments.filter(row => changes.courses.removed.includes(row.course.code));
    if (curriculum && removed.length) {
      const used = await manager.getRepository(StudentCourseResult).createQueryBuilder('result')
        .innerJoin(StudentProfile, 'profile', 'profile.user_id = result.user_id')
        .select('DISTINCT result.course_id', 'course_id')
        .where('profile.curriculum_id = :curriculumId', { curriculumId: curriculum.id })
        .andWhere('result.course_id IN (:...ids)', { ids: removed.map(row => row.course_id) })
        .getRawMany<{ course_id: string }>();
      for (const { course_id } of used) warnings.push(assignmentCodes.get(course_id) + ': giữ kết quả sinh viên dưới dạng môn ngoài CTĐT.');
    }
    const removedSpecs = specs.filter(spec => changes.specializations.removed.includes(spec.code));
    if (removedSpecs.length) {
      const chosen = await manager.getRepository(StudentProfile).createQueryBuilder('profile')
        .select('profile.specialization_id', 'id').addSelect('COUNT(*)', 'count')
        .where('profile.specialization_id IN (:...ids)', { ids: removedSpecs.map(spec => spec.id) })
        .groupBy('profile.specialization_id')
        .getRawMany<{ id: string; count: string }>();
      for (const { id, count } of chosen) {
        warnings.push(specCodes.get(id) + `: ${count} sinh viên đang chọn chuyên ngành bị xóa; hồ sơ của họ sẽ bỏ chuyên ngành.`);
      }
    }
    const ordered = (rows: Rows) => Object.entries(rows).map(([key, values]) => [
      key, sorted([...values.keys()]).map(item => [item, values.get(item)]),
    ]);
    const revision = createHash('sha256').update(serialize([ordered(before), ordered(after), sorted(warnings)])).digest('hex');
    return {
      curriculum, catalogue, assignments, blocks, specs, groups,
      preview: { code: file.curriculum.code, revision, changes, warnings: sorted(warnings) },
    };
  }

  private async apply(manager: EntityManager, file: CurriculumFile, state: Awaited<ReturnType<CurriculumImportService['review']>>) {
    const curriculum = await manager.save(Curriculum, { id: state.curriculum?.id, ...file.curriculum });
    const curriculum_id = curriculum.id;
    const scope = { curriculum_id };
    const courses = state.catalogue;
    const changes = state.preview.changes;
    const additions = file.courses.filter(item => !courses.has(item.code));
    if (additions.length) {
      await manager.insert(Course, additions.map(({ code, name, credits }) => ({ code, name, credits })));
      for (const course of await manager.findBy(Course, { code: In(additions.map(item => item.code)) })) courses.set(course.code, course);
    }
    const courseId = (code: string) => courses.get(code)!.id;
    await manager.delete(CourseRelation, scope);
    await manager.delete(CourseCategoryMember, scope);
    await manager.delete(CourseGroupMember, scope);
    const removedGroups = state.groups.filter(item => changes.elective_groups.removed.includes(item.name));
    // Đổi cấu trúc nhóm trước khi xóa nhóm gốc/chuyên ngành cũ để giữ ID của nhóm còn tồn tại.
    const specIds = new Map(state.specs.map(item => [item.code, item.id]));
    for (const spec of file.specializations) {
      const saved = await manager.save(CurriculumSpecialization, { id: specIds.get(spec.code), ...scope, ...spec });
      specIds.set(spec.code, saved.id);
    }
    const groupIds = new Map(state.groups.map(item => [item.name, item.id]));
    const groups = [...file.elective_groups].sort((a, b) => Number(!!a.parent_group) - Number(!!b.parent_group));
    for (const group of groups) {
      const saved = await manager.save(CourseGroup, {
        id: groupIds.get(group.name), ...scope, name: group.name,
        required_count: group.required_count, required_credits: group.required_credits,
        pool_scope: group.scope as CourseGroupScope,
        specialization_id: group.specialization_code ? specIds.get(group.specialization_code) : null,
        parent_group_id: group.parent_group ? groupIds.get(group.parent_group) : null,
      });
      groupIds.set(group.name, saved.id);
    }
    if (removedGroups.length) await manager.delete(CourseGroup, { ...scope, id: In(removedGroups.map(item => item.id)) });
    if (changes.specializations.removed.length) {
      const removedIds = state.specs.filter(item => changes.specializations.removed.includes(item.code)).map(item => item.id);
      // Hồ sơ trỏ tới chuyên ngành bị xóa (khóa ngoại không có ON DELETE): bỏ chuyên ngành, sinh viên chọn lại.
      await manager.update(StudentProfile, { specialization_id: In(removedIds) }, { specialization_id: null });
      await manager.delete(CurriculumSpecialization, { ...scope, id: In(removedIds) });
    }
    if (changes.knowledge_blocks.removed.length) await manager.delete(CourseCategory, { ...scope, name: In(changes.knowledge_blocks.removed) });
    const removed = state.assignments.filter(row => changes.courses.removed.includes(row.course.code));
    if (removed.length) await manager.delete(CurriculumCourse, { ...scope, course_id: In(removed.map(row => row.course_id)) });
    await manager.upsert(CurriculumCourse, file.courses.map(item => ({
      ...scope, course_id: courseId(item.code), recommended_year: item.recommended_year, recommended_term: item.recommended_term,
    })), ['curriculum_id', 'course_id']);
    const blockIds = new Map(state.blocks.map(item => [item.name, item.id]));
    const memberships: { curriculum_id: string; category_id: string; course_id: string }[] = [];
    for (const item of file.knowledge_blocks) {
      const block = await manager.save(CourseCategory, { id: blockIds.get(item.name), ...scope, code: item.code, name: item.name });
      for (const code of item.course_codes) memberships.push({ ...scope, category_id: block.id, course_id: courseId(code) });
    }
    if (memberships.length) await manager.insert(CourseCategoryMember, memberships);
    const groupMembers = groups.flatMap(item => item.course_codes.map(code => ({
      ...scope, group_id: groupIds.get(item.name)!, course_id: courseId(code),
    })));
    if (groupMembers.length) await manager.insert(CourseGroupMember, groupMembers);
    if (file.relations.length) await manager.insert(CourseRelation, file.relations.map(edge => ({
      ...scope, course_id: courseId(edge.course_code), related_course_id: courseId(edge.related_course_code), type: edge.type,
    })));
  }
}
