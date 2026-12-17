import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { AuthModule } from '../auth/auth.module';
import { CourseController } from '../course/course.controller';
import { CourseService } from '../course/course.service';
import { Course } from '../course/entities/course.entity';
import { CourseOpenedSemester } from '../course/entities/course-opened-semester.entity';
import { CoursePlanningRule } from '../planner/graduation-policy';
import { CurriculumContentController } from './curriculum-content.controller';
import { CurriculumContentService } from './curriculum-content.service';
import { CurriculumImportController } from './curriculum-import.controller';
import { CurriculumImportService } from './curriculum-import.service';
import { CurriculumController } from './curriculum.controller';
import { CurriculumService } from './curriculum.service';
import { CourseCategoryMember } from './entities/course-category-member.entity';
import { CourseCategory } from './entities/course-category.entity';
import { CourseGroupMember } from './entities/course-group-member.entity';
import { CourseGroup } from './entities/course-group.entity';
import { CourseRelation } from './entities/course-relation.entity';
import { CurriculumCourse } from './entities/curriculum-course.entity';
import { CurriculumSpecialization } from './entities/curriculum-specialization.entity';
import { Curriculum } from './entities/curriculum.entity';

@Module({
  imports: [
    TypeOrmModule.forFeature([
      Curriculum, CurriculumCourse, CourseGroup, CourseGroupMember, CourseCategory, CourseCategoryMember,
      CourseRelation, CurriculumSpecialization, Course, CourseOpenedSemester, CoursePlanningRule,
    ]),
    AuthModule,
  ],
  controllers: [CourseController, CurriculumImportController, CurriculumController, CurriculumContentController],
  providers: [CourseService, CurriculumImportService, CurriculumService, CurriculumContentService],
  exports: [CourseService, CurriculumService, CurriculumContentService],
})
export class CurriculumModule {}
