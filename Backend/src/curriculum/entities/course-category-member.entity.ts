import { Column, Entity, JoinColumn, ManyToOne, PrimaryColumn } from 'typeorm';
import { CurriculumCourse } from './curriculum-course.entity';
import { CourseCategory } from './course-category.entity';

@Entity('knowledge_block_courses')
export class CourseCategoryMember {
  @Column({ type: 'uuid' })
  curriculum_id!: string;

  @PrimaryColumn({ type: 'uuid', name: 'block_id' })
  category_id!: string;

  @PrimaryColumn({ type: 'uuid' })
  course_id!: string;

  @ManyToOne(() => CourseCategory, { onDelete: 'CASCADE' })
  @JoinColumn([
    { name: 'block_id', referencedColumnName: 'id', foreignKeyConstraintName: 'FK_category_member_category' },
    { name: 'curriculum_id', referencedColumnName: 'curriculum_id', foreignKeyConstraintName: 'FK_category_member_category' },
  ])
  category!: CourseCategory;

  @ManyToOne(() => CurriculumCourse, { onDelete: 'CASCADE' })
  @JoinColumn([
    { name: 'curriculum_id', referencedColumnName: 'curriculum_id', foreignKeyConstraintName: 'FK_category_member_assignment' },
    { name: 'course_id', referencedColumnName: 'course_id', foreignKeyConstraintName: 'FK_category_member_assignment' },
  ])
  curriculum_course!: CurriculumCourse;
}
