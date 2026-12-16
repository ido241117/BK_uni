import type { UserRole } from './roles';

export interface Account {
    id: string;
    email: string;
    role: UserRole;
}

export interface Credentials {
    email: string;
    password: string;
}
