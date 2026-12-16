import { Navigate, type RouteObject } from 'react-router';
import { ROLE } from '@/types';
import { lazy } from '@/utils/lazy';
import { RequireAccess } from './guards';

const CoursesPage = lazy(() => import('@/pages/courses'));
const CourseDetailPage = lazy(() => import('@/pages/courses/detail'));
const RecommendationsPage = lazy(() => import('@/pages/recommendations'));
const AnalyticsPage = lazy(() => import('@/pages/analytics'));
const SkillTreePage = lazy(() => import('@/pages/skill-tree'));
const ProfilePage = lazy(() => import('@/pages/profile'));
const CurriculumPage = lazy(() => import('@/pages/curriculum'));

/** Route cho sinh viên (đã bọc `RequireAuth` + `PrivateLayout` ở `routes/index`). */
export const studentRoutes: RouteObject[] = [
    {
        element: <RequireAccess roles={[ROLE.STUDENT, ROLE.ADMIN]} />,
        children: [
            { path: 'courses', Component: CoursesPage },
            { path: 'courses/:code', Component: CourseDetailPage },
            // Hai trang cũ đã gộp vào /courses; giữ đường dẫn để link/bookmark cũ không gãy.
            { path: 'student-courses', element: <Navigate to="/courses" replace /> },
            { path: 'plan', element: <Navigate to="/courses" replace /> },
        ],
    },
    { path: 'regulations', element: <Navigate to="/courses" replace /> },
    {
        element: <RequireAccess roles={[ROLE.STUDENT]} />,
        children: [{ path: 'curriculum', Component: CurriculumPage }],
    },
    {
        element: <RequireAccess roles={[ROLE.STUDENT]} />,
        children: [{ path: 'recommendations', Component: RecommendationsPage }],
    },
    {
        element: <RequireAccess roles={[ROLE.STUDENT]} />,
        children: [{ path: 'analytics', Component: AnalyticsPage }],
    },
    {
        element: <RequireAccess roles={[ROLE.STUDENT]} />,
        children: [{ path: 'skill-tree', Component: SkillTreePage }],
    },
    {
        element: <RequireAccess roles={[ROLE.STUDENT, ROLE.ADMIN]} />,
        children: [{ path: 'profile', Component: ProfilePage }],
    },
];

export default studentRoutes;
