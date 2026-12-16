import { GraduationRule, CoursePlanningRule } from '../planner/graduation-policy';
import { roadmapEntities } from '../planner/roadmap.entities';
import { User } from '../user/entities/user.entity';
import { CourseOutline } from '../outline/entities/course-outline.entity';
import { CourseOutlineRelation } from '../outline/entities/course-outline-relation.entity';
import { AuthSession } from '../auth/entities/auth-session.entity';
import { Course } from '../course/entities/course.entity';
import { CourseOpenedSemester } from '../course/entities/course-opened-semester.entity';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { CourseCategory } from '../curriculum/entities/course-category.entity';
import { CourseCategoryMember } from '../curriculum/entities/course-category-member.entity';
import { CourseGroup } from '../curriculum/entities/course-group.entity';
import { CourseGroupMember } from '../curriculum/entities/course-group-member.entity';
import { CourseRelation } from '../curriculum/entities/course-relation.entity';
import { CurriculumSpecialization } from '../curriculum/entities/curriculum-specialization.entity';
import { StudentProfile } from '../student/entities/student-profile.entity';
import { StudentCourseResult } from '../student/entities/student-course-result.entity';
import { StudentPlannerSettings } from '../student/entities/student-planner-settings.entity';

export const entities = [
  GraduationRule, CoursePlanningRule, User, AuthSession, Course, CourseOpenedSemester, Curriculum, CurriculumCourse,
  CourseGroup, CourseGroupMember, CourseCategory, CourseCategoryMember, CourseRelation,
  CurriculumSpecialization, StudentProfile, StudentCourseResult,
  CourseOutline, CourseOutlineRelation, StudentPlannerSettings, ...roadmapEntities,
];
