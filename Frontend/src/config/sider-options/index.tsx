import {
    LuBookOpen,
    LuChartColumn,
    LuGraduationCap,
    LuLayoutGrid,
    LuNetwork,
    LuScrollText,
    LuSparkles,
    LuUserRound,
} from 'react-icons/lu';
import { ROLE, type NavItem } from '@/types';

/**
 * Menu khai báo (không hard-code trong layout). Sider chỉ việc lọc theo vai trò
 * rồi đổ ra antd Menu.
 */
export const sidebarMenu: NavItem[] = [
    {
        key: 'student.courses',
        label: 'Môn học & kế hoạch',
        path: '/courses',
        icon: <LuBookOpen />,
        group: 'KHÔNG GIAN CỦA BẠN',
        roles: [ROLE.STUDENT],
    },
    {
        key: 'student.recommendations',
        label: 'Gợi ý học phần',
        path: '/recommendations',
        icon: <LuSparkles />,
        group: 'KHÔNG GIAN CỦA BẠN',
        roles: [ROLE.STUDENT],
    },
    {
        // Chỉ đọc (giới thiệu, kế hoạch giảng dạy, khối, chuyên ngành, quy định); chọn chương trình ở Hồ sơ.
        key: 'student.curriculum',
        label: 'Chương trình đào tạo',
        path: '/curriculum',
        icon: <LuScrollText />,
        group: 'TÌM HIỂU THÊM',
        roles: [ROLE.STUDENT],
    },
    {
        // Nhìn lại và hiện tại (GPA, tín chỉ, kỳ đang học); tương lai ở Gợi ý học phần.
        key: 'student.analytics',
        label: 'Phân tích học tập',
        path: '/analytics',
        icon: <LuChartColumn />,
        group: 'TÌM HIỂU THÊM',
        roles: [ROLE.STUDENT],
    },
    {
        // Cây điều kiện môn của cả chương trình; tính năng lớn nên trang riêng.
        key: 'student.skill-tree',
        label: 'Cây môn học',
        path: '/skill-tree',
        icon: <LuNetwork />,
        group: 'TÌM HIỂU THÊM',
        roles: [ROLE.STUDENT],
    },
    {
        key: 'account.profile',
        label: 'Hồ sơ cá nhân',
        path: '/profile',
        icon: <LuUserRound />,
        group: 'TÀI KHOẢN',
        roles: [ROLE.STUDENT],
    },
    {
        key: 'admin.curricula',
        label: 'Chương trình đào tạo',
        path: '/admin/curricula',
        icon: <LuLayoutGrid />,
        group: 'QUẢN TRỊ',
        roles: [ROLE.ADMIN],
    },
    {
        key: 'admin.courses',
        label: 'Quản lý môn học',
        path: '/admin/courses',
        icon: <LuGraduationCap />,
        group: 'QUẢN TRỊ',
        roles: [ROLE.ADMIN],
    },
];

/** Lọc menu theo vai trò của người dùng hiện tại. */
export const filterSidebarMenu = (
    items: NavItem[],
    canView: (item: NavItem) => boolean,
): NavItem[] => items
    .filter(canView)
    .map(item => ({ ...item, children: item.children?.filter(canView) }));
