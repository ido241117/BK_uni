import { Column, Entity, JoinColumn, OneToOne } from 'typeorm';
import { BaseEntityCustom } from '../../common/entities/base-custom.entity';
import { User } from '../../user/entities/user.entity';

/**
 * T43: trạng thái trang Gợi ý của một sinh viên (kịch bản what-if, lộ trình đang xem, các bản đã lưu), mỗi tài khoản
 * một dòng. Đây là trạng thái giao diện do frontend định nghĩa nên lưu nguyên một object JSON; bộ giải không đọc.
 */
@Entity('student_planner_settings')
export class StudentPlannerSettings extends BaseEntityCustom {
  @Column({ type: 'uuid', unique: true })
  user_id!: string;

  @OneToOne(() => User, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'user_id', foreignKeyConstraintName: 'FK_student_planner_settings_user' })
  user!: User;

  @Column({ type: 'jsonb' })
  settings!: Record<string, unknown>;
}
