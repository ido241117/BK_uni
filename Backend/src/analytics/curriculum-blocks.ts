/**
 * Tiến độ theo khối của chương trình, **chép đúng** `Frontend/src/utils/curriculum-credits.ts`
 * (`computeCurriculumBlocks`, `groupRequiredCredits`, `groupRequiredCount`). Trang Môn học dùng hàm đó cho
 * "Số tín chỉ tích lũy" khi chưa nhập myBK; trang Phân tích phải ra cùng số. Sửa bên nào thì sửa cả hai.
 *
 * Thứ tự đầu vào quyết định kết quả (môn thuộc nhiều khối tính cho khối đầu tiên; lấy môn dần tới khi đủ):
 *  - `groups`: như `GET /curricula/:id/groups` (tên A→Z, khối gốc trước khối chuyên ngành);
 *  - `members` và `credited`: theo `course_id` tăng dần (như API thành viên khối và `/student-courses/me`).
 */

export type BlockCourse = { course_id: string; credits: number };

export type BlockGroup = {
  id: string;
  name: string;
  specialization_id: string | null;
  pool_scope: string; // 'listed' | 'any'
  pool_course_credits: number | null;
  required_count: number | null;
  required_credits: number | null;
  members: BlockCourse[];
};

export type BlockProgress = {
  /** null = khối "môn bắt buộc" (môn không thuộc khối liệt kê nào). */
  group: BlockGroup | null;
  needCount: number;
  needCredits: number;
  doneCount: number;
  doneCredits: number;
  countedCourseIds: string[];
};

const LISTED = 'listed';
const ANY = 'any';

export function groupRequiredCredits(group: BlockGroup): number {
  if (group.required_credits !== null) return group.required_credits;
  if (group.required_count === null) return 0;
  if (group.pool_scope === LISTED && group.required_count === group.members.length) {
    return group.members.reduce((total, member) => total + member.credits, 0);
  }
  const unitCredits = group.members[0]?.credits ?? 0;
  return group.required_count * unitCredits;
}

export function groupRequiredCount(group: BlockGroup): number {
  if (group.required_count !== null) return group.required_count;
  if (group.required_credits === null) return 0;
  const unitCredits = group.pool_scope === ANY ? group.pool_course_credits : group.members[0]?.credits;
  return unitCredits ? Math.ceil(group.required_credits / unitCredits) : 0;
}

/** So uuid như Postgres (từng byte của chuỗi hex), không dùng localeCompare. */
export const byCourseId = (a: BlockCourse, b: BlockCourse) =>
  (a.course_id < b.course_id ? -1 : a.course_id > b.course_id ? 1 : 0);

/**
 * Sắp như API. `groups` phải đã theo `ORDER BY name` của database (collation DB, không sắp lại bằng JS);
 * ở đây chỉ đưa khối gốc lên trước (sort ổn định) và sắp thành viên theo course_id.
 */
export function orderGroupsLikeApi(groups: BlockGroup[]): BlockGroup[] {
  return [...groups]
    .sort((a, b) => Number(a.specialization_id !== null) - Number(b.specialization_id !== null))
    .map((g) => ({ ...g, members: [...g.members].sort(byCourseId) }));
}

export function computeCurriculumBlocks(
  courses: BlockCourse[],
  allGroups: BlockGroup[],
  credited: BlockCourse[],
): BlockProgress[] {
  const groups = allGroups.filter((group) => group.specialization_id === null);
  const listedGroups = groups.filter((group) => group.pool_scope === LISTED);
  const anyGroups = groups.filter((group) => group.pool_scope === ANY);

  const groupIndexByCourseId = new Map<string, number>();
  listedGroups.forEach((group, index) => group.members.forEach((member) => {
    if (!groupIndexByCourseId.has(member.course_id)) groupIndexByCourseId.set(member.course_id, index);
  }));
  const standalone = courses.filter((item) => !groupIndexByCourseId.has(item.course_id));
  const standaloneIds = new Set(standalone.map((item) => item.course_id));

  const standaloneDone: BlockCourse[] = [];
  const creditedByGroup = listedGroups.map(() => [] as BlockCourse[]);
  const outsideCurriculum: BlockCourse[] = [];
  for (const course of credited) {
    const groupIndex = groupIndexByCourseId.get(course.course_id);
    if (groupIndex !== undefined) creditedByGroup[groupIndex].push(course);
    else if (standaloneIds.has(course.course_id)) standaloneDone.push(course);
    else outsideCurriculum.push(course);
  }

  const fillGroup = (group: BlockGroup, candidates: BlockCourse[]): BlockProgress => {
    const needCount = groupRequiredCount(group);
    const needCredits = groupRequiredCredits(group);
    const taken: BlockCourse[] = [];
    let credits = 0;
    for (const course of candidates) {
      if (taken.length >= needCount && credits >= needCredits) break;
      taken.push(course);
      credits += course.credits;
    }
    return {
      group, needCount, needCredits,
      doneCount: Math.min(taken.length, needCount),
      doneCredits: Math.min(credits, needCredits),
      countedCourseIds: taken.map((course) => course.course_id),
    };
  };

  const blocks: BlockProgress[] = [{
    group: null,
    needCount: standalone.length,
    needCredits: standalone.reduce((total, item) => total + item.credits, 0),
    doneCount: standaloneDone.length,
    doneCredits: standaloneDone.reduce((total, course) => total + course.credits, 0),
    countedCourseIds: standaloneDone.map((course) => course.course_id),
  }];
  listedGroups.forEach((group, index) => blocks.push(fillGroup(group, creditedByGroup[index])));

  let freeCandidates = outsideCurriculum;
  for (const group of anyGroups) {
    const eligible = freeCandidates.filter((course) => (
      group.pool_course_credits === null || course.credits === group.pool_course_credits
    ));
    const block = fillGroup(group, eligible);
    const taken = new Set(block.countedCourseIds);
    freeCandidates = freeCandidates.filter((course) => !taken.has(course.course_id));
    blocks.push(block);
  }
  return blocks;
}
