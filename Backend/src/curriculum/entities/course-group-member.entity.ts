import { Column, Entity, JoinColumn, ManyToOne, PrimaryColumn } from 'typeorm';
import { CurriculumCourse } from './curriculum-course.entity';
import { CourseGroup } from './course-group.entity';

@Entity('elective_group_courses')
export class CourseGroupMember {
  @Column({ type: 'uuid' })
  curriculum_id!: string;

  @PrimaryColumn({ type: 'uuid' })
  group_id!: string;

  @PrimaryColumn({ type: 'uuid' })
  course_id!: string;

  @ManyToOne(() => CourseGroup, { onDelete: 'CASCADE' })
  @JoinColumn([
    { name: 'group_id', referencedColumnName: 'id', foreignKeyConstraintName: 'FK_group_member_group' },
    { name: 'curriculum_id', referencedColumnName: 'curriculum_id', foreignKeyConstraintName: 'FK_group_member_group' },
  ])
  group!: CourseGroup;

  @ManyToOne(() => CurriculumCourse, { onDelete: 'CASCADE' })
  @JoinColumn([
    { name: 'curriculum_id', referencedColumnName: 'curriculum_id', foreignKeyConstraintName: 'FK_group_member_assignment' },
    { name: 'course_id', referencedColumnName: 'course_id', foreignKeyConstraintName: 'FK_group_member_assignment' },
  ])
  curriculum_course!: CurriculumCourse;
}
