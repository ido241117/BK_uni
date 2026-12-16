import { Column, CreateDateColumn, Entity, PrimaryGeneratedColumn } from 'typeorm';
import { ROLE } from '../enum/role';

@Entity('users')
export class User {
  @PrimaryGeneratedColumn('uuid')
  id!: string;

  @CreateDateColumn({ type: 'timestamptz' })
  created_at!: Date;

  @Column({ type: 'varchar', length: 255, unique: true })
  email!: string;

  @Column({ name: 'password_hash', type: 'varchar', length: 255, select: false })
  password!: string;

  @Column({
    type: 'enum',
    enum: ['student', 'admin'],
    enumName: 'user_role',
    default: 'student',
    transformer: {
      to: (role: ROLE) => role.toLowerCase(),
      from: (role: string) => role.toUpperCase() as ROLE,
    },
  })
  role!: ROLE;
}
