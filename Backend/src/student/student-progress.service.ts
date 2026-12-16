import { BadRequestException, Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { EntityManager, In, Repository } from 'typeorm';
import { Course } from '../course/entities/course.entity';
import { CourseCategoryMember } from '../curriculum/entities/course-category-member.entity';
import { CourseGroup } from '../curriculum/entities/course-group.entity';
import { CourseGroupMember } from '../curriculum/entities/course-group-member.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { BulkUpsertStudentCoursesDto } from './dto/bulk-upsert-student-courses.dto';
import { CourseResultStatus, StudentCourseResult } from './entities/student-course-result.entity';
import { StudentProfile } from './entities/student-profile.entity';
import { StudentCourseStatus } from './enum/student-course-status';
import { MybkExcelRow, readMybkExcel } from './mybk-excel';

const toResult = {
  [StudentCourseStatus.IN_PROGRESS]: CourseResultStatus.IN_PROGRESS,
  [StudentCourseStatus.COMPLETED]: CourseResultStatus.PASSED,
  [StudentCourseStatus.FAILED]: CourseResultStatus.FAILED,
} as const;

export const toStudentStatus = (status: CourseResultStatus): StudentCourseStatus => ({
  [CourseResultStatus.IN_PROGRESS]: StudentCourseStatus.IN_PROGRESS,
  [CourseResultStatus.PASSED]: StudentCourseStatus.COMPLETED,
  [CourseResultStatus.FAILED]: StudentCourseStatus.FAILED,
})[status];

@Injectable()
export class StudentProgressService {
  constructor(
    @InjectRepository(StudentCourseResult) private readonly results: Repository<StudentCourseResult>,
  ) {}

  async list(userId: string) {
    const rows = await this.results.find({ where: { user_id: userId }, relations: { course: true } });
    return rows.map(row => ({
      user_id: userId, course_id: row.course_id, course: row.course,
      status: toStudentStatus(row.status), score: row.score, letter_grade: row.letter_grade,
    }));
  }

  private async profile(manager: EntityManager, userId: string, lock = false) {
    const profile = await manager.findOne(StudentProfile, {
      where: { user_id: userId },
      ...(lock ? { lock: { mode: 'pessimistic_write' } } : {}),
    });
    if (!profile) throw new BadRequestException('Hãy chọn chương trình đào tạo ở trang Hồ sơ.');
    return profile;
  }

  async adjust(userId: string, dto: BulkUpsertStudentCoursesDto) {
    const ids = [...dto.items.map(item => item.course_id), ...(dto.remove_course_ids ?? [])];
    if (new Set(ids).size !== ids.length) throw new BadRequestException('Mỗi môn chỉ được xuất hiện một lần.');
    await this.results.manager.transaction(async manager => {
      await this.profile(manager, userId, true);
      const removals = [...(dto.remove_course_ids ?? []), ...dto.items
        .filter(item => item.status === StudentCourseStatus.NOT_STARTED).map(item => item.course_id)];
      const updates = dto.items.filter(item => item.status !== StudentCourseStatus.NOT_STARTED);
      if (updates.length && await manager.countBy(Course, { id: In(updates.map(item => item.course_id)) }) !== updates.length) {
        throw new BadRequestException('Có môn học không tồn tại.');
      }
      if (removals.length) await manager.delete(StudentCourseResult, { user_id: userId, course_id: In(removals) });
      if (updates.length) {
        const current = new Map((await manager.findBy(StudentCourseResult, {
          user_id: userId, course_id: In(updates.map(item => item.course_id)),
        })).map(row => [row.course_id, row]));
        // Đổi trạng thái bằng tay thì điểm cũ không còn đúng: chỉ giữ điểm khi trạng thái không đổi.
        await manager.createQueryBuilder().insert().into(StudentCourseResult)
          .values(updates.map(item => {
            const status = toResult[item.status as keyof typeof toResult];
            const prev = current.get(item.course_id);
            const keep = prev?.status === status;
            return {
              user_id: userId, course_id: item.course_id, status,
              score: keep ? prev.score : null, letter_grade: keep ? prev.letter_grade : null,
            };
          }))
          .orUpdate(['status', 'score', 'letter_grade'], ['user_id', 'course_id']).execute();
      }
    });
    return this.list(userId);
  }

  private async review(manager: EntityManager, profile: StudentProfile, rows: MybkExcelRow[], totalCredits: number | null) {
    const curriculumId = profile.curriculum_id;
    const [courses, assignments, memberships, existing, groups, groupMembers] = await Promise.all([
      manager.findBy(Course, { code: In([...new Set(rows.map(row => row.code))]) }),
      manager.find(CurriculumCourse, { where: { curriculum_id: curriculumId }, relations: { course: true } }),
      manager.find(CourseCategoryMember, { where: { curriculum_id: curriculumId }, relations: { category: true } }),
      manager.findBy(StudentCourseResult, { user_id: profile.user_id }),
      manager.findBy(CourseGroup, { curriculum_id: curriculumId }),
      manager.findBy(CourseGroupMember, { curriculum_id: curriculumId }),
    ]);
    const codes = new Map(courses.map(course => [course.code, course]));
    const inCurriculum = new Set(assignments.map(course => course.course_id));
    const current = new Map(existing.map(result => [result.course_id, result]));
    const blockCodes = new Map<string, Set<string>>();
    for (const member of memberships) {
      const code = member.category.code;
      if (!code) continue;
      const set = blockCodes.get(member.course_id) ?? new Set<string>();
      set.add(code);
      blockCodes.set(member.course_id, set);
    }
    const warnings = new Set<string>();
    const creditsById = new Map(assignments.map(assignment => [assignment.course_id, assignment.course.credits]));
    const grouped = new Set<string>();
    let requiredGroupCredits = 0;
    let knownTotal = true;
    for (const group of groups.filter(item => !item.parent_group_id)) {
      const members = groupMembers.filter(member => member.group_id === group.id);
      members.forEach(member => grouped.add(member.course_id));
      const credits = members.map(member => creditsById.get(member.course_id) ?? 0);
      credits.sort((a, b) => a - b);
      const count = group.required_count;
      const fixedCredits = count !== null && count <= credits.length
        && (count === credits.length || credits[0] === credits.at(-1));
      const sum = fixedCredits ? credits.slice(0, count).reduce((result, value) => result + value, 0) : null;
      if (group.required_credits !== null) requiredGroupCredits += group.required_credits;
      else if (sum !== null) requiredGroupCredits += sum;
      else knownTotal = false;
    }
    const requiredCredits = assignments.filter(assignment => !grouped.has(assignment.course_id))
      .reduce((sum, assignment) => sum + assignment.course.credits, requiredGroupCredits);
    if (knownTotal && totalCredits !== null && totalCredits !== requiredCredits) {
      warnings.add(`Tệp ghi ${totalCredits} tín chỉ CTĐT, chương trình trong hồ sơ có ${requiredCredits} tín chỉ.`);
    }
    const relevant = new Map<string, MybkExcelRow>();
    for (const row of rows) {
      const course = codes.get(row.code);
      if (!course) {
        warnings.add(row.code + ': mã môn chưa có trong danh mục.');
        continue;
      }
      if (row.credits !== course.credits) warnings.add(row.code + ': số tín chỉ khác danh mục.');
      const expected = blockCodes.get(course.id);
      if ((!inCurriculum.has(course.id) && row.block !== 'NGOAICTDT')
        || (inCurriculum.has(course.id) && (row.block === 'NGOAICTDT' || (expected && !expected.has(row.block))))) {
        warnings.add(row.code + ': khối trong tệp khác chương trình của hồ sơ.');
      }
      const prev = relevant.get(course.id);
      if (prev && (prev.status !== row.status || prev.score !== row.score || prev.letter_grade !== row.letter_grade)) {
        throw new BadRequestException(row.code + ': có nhiều dòng kết quả khác nhau.');
      }
      relevant.set(course.id, row);
    }
    const results = [...relevant].flatMap(([courseId, row]) => {
      const prev = current.get(courseId);
      if (prev?.status === CourseResultStatus.IN_PROGRESS) {
        warnings.add(row.code + ': giữ trạng thái đang học đã khai.');
        return [];
      }
      if (prev?.status === row.status && Number(prev.score) === Number(row.score)
        && (prev.score === null) === (row.score === null) && prev.letter_grade === row.letter_grade) return [];
      return [{
        user_id: profile.user_id, course_id: courseId, status: row.status, score: row.score, letter_grade: row.letter_grade,
        code: row.code, previous_status: prev ? toStudentStatus(prev.status) : StudentCourseStatus.NOT_STARTED,
      }];
    });
    return { results, warnings: [...warnings] };
  }

  async previewExcel(userId: string, file: Buffer) {
    const { rows, totalCredits } = await readMybkExcel(file);
    const manager = this.results.manager;
    const profile = await this.profile(manager, userId);
    const { results, warnings } = await this.review(manager, profile, rows, totalCredits);
    return {
      curriculum_id: profile.curriculum_id,
      warnings,
      changes: results.map(row => ({
        code: row.code, previous_status: row.previous_status,
        status: toStudentStatus(row.status), score: row.score, letter_grade: row.letter_grade,
      })),
    };
  }

  async importExcel(userId: string, file: Buffer, curriculumId: string) {
    const { rows, totalCredits } = await readMybkExcel(file);
    return this.results.manager.transaction(async manager => {
      const profile = await this.profile(manager, userId, true);
      if (profile.curriculum_id !== curriculumId) {
        throw new BadRequestException('Chương trình trong hồ sơ đã đổi. Hãy xem trước tệp lại.');
      }
      const { results, warnings } = await this.review(manager, profile, rows, totalCredits);
      if (results.length) {
        await manager.upsert(StudentCourseResult, results.map(row => ({
          user_id: row.user_id, course_id: row.course_id, status: row.status,
          score: row.score, letter_grade: row.letter_grade,
        })), ['user_id', 'course_id']);
      }
      return { written_courses: results.length, warnings };
    });
  }
}
