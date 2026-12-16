import type { RouteObject } from 'react-router';
import { ROLE } from '@/types';
import { lazy } from '@/utils/lazy';
import { RequireAccess } from './guards';

const AdminCurriculaPage = lazy(() => import('@/pages/admin/curricula'));
const CurriculumDetailPage = lazy(() => import('@/pages/admin/curricula/detail'));
const AdminCoursesPage = lazy(() => import('@/pages/admin/courses'));

/** Route quản trị (đã bọc `RequireAuth` + `PrivateLayout` ở `routes/index`). */
export const adminRoutes: RouteObject[] = [
    {
        element: <RequireAccess roles={[ROLE.ADMIN]} />,
        children: [
            { path: 'admin/curricula', Component: AdminCurriculaPage },
            { path: 'admin/curricula/create', Component: AdminCurriculaPage },
            { path: 'admin/curricula/:id', Component: CurriculumDetailPage },
        ],
    },
    {
        element: <RequireAccess roles={[ROLE.ADMIN]} />,
        children: [{ path: 'admin/courses', Component: AdminCoursesPage }],
    },
];

export default adminRoutes;
