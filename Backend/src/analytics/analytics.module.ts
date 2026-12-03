import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { AuthModule } from '../auth/auth.module';
import { CourseCategoryMember } from '../curriculum/entities/course-category-member.entity';
import { CourseCategory } from '../curriculum/entities/course-category.entity';
import { CourseGroupMember } from '../curriculum/entities/course-group-member.entity';
import { CourseGroup } from '../curriculum/entities/course-group.entity';
import { CourseRelation } from '../curriculum/entities/course-relation.entity';
import { CurriculumSpecialization } from '../curriculum/entities/curriculum-specialization.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { CourseOutline } from '../outline/entities/course-outline.entity';
import { StudentCourse } from '../student/entities/student-course.entity';
import { StudentProfile } from '../student/entities/student-profile.entity';
import { StudentProgressImport } from '../student/entities/student-progress-import.entity';
import { AnalyticsController } from './analytics.controller';
import { AnalyticsService } from './analytics.service';

@Module({
  imports: [
    TypeOrmModule.forFeature([
      StudentProfile, StudentCourse, Curriculum, CurriculumCourse, CourseCategory, CourseCategoryMember,
      CourseRelation, CourseOutline, StudentProgressImport, CurriculumSpecialization, CourseGroup, CourseGroupMember,
    ]),
    AuthModule,
  ],
  controllers: [AnalyticsController],
  providers: [AnalyticsService],
})
export class AnalyticsModule {}
