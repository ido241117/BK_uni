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
import { PAGE_RESOURCES, toPageViewPermission } from '@/config/access-control/page-resources';

/**
 * Menu khai báo (không hard-code trong layout). Sider chỉ việc lọc theo quyền
 * rồi đổ ra antd Menu.
 */
export const sidebarMenu: NavItem[] = [
    {
        key: 'student.courses',
        label: 'Môn học & kế hoạch',
        path: '/courses',
        icon: <LuBookOpen />,
        group: 'HỌC TẬP',
        roles: [ROLE.STUDENT],
        permission: toPageViewPermission(PAGE_RESOURCES.COURSES),
    },
    {
        // Chỉ đọc (giới thiệu, kế hoạch giảng dạy, khối, chuyên ngành, quy định); chọn chương trình ở Hồ sơ.
        key: 'student.curriculum',
        label: 'Chương trình đào tạo',
        path: '/curriculum',
        icon: <LuScrollText />,
        group: 'HỌC TẬP',
        roles: [ROLE.STUDENT],
        permission: toPageViewPermission(PAGE_RESOURCES.CURRICULUM),
    },
    // Người duyệt 22/11: tạm ẩn mục "Quy định tốt nghiệp" (điều kiện tốt nghiệp đã sửa được ở Hiệu chỉnh trang Môn học).
    // Trang /regulations vẫn còn; bật lại thì bỏ comment và thêm lại import LuFileCheck.
    // {
    //     key: 'student.regulations',
    //     label: 'Quy định tốt nghiệp',
    //     path: '/regulations',
    //     icon: <LuFileCheck />,
    //     group: 'HỌC TẬP',
    //     roles: [ROLE.STUDENT],
    //     permission: toPageViewPermission(PAGE_RESOURCES.REGULATIONS),
    // },
    {
        key: 'student.recommendations',
        label: 'Gợi ý học phần',
        path: '/recommendations',
        icon: <LuSparkles />,
        group: 'HỌC TẬP',
        roles: [ROLE.STUDENT],
        permission: toPageViewPermission(PAGE_RESOURCES.RECOMMENDATIONS),
    },
    {
        // Nhìn lại và hiện tại (GPA, tín chỉ, kỳ đang học); tương lai ở Gợi ý học phần.
        key: 'student.analytics',
        label: 'Phân tích học tập',
        path: '/analytics',
        icon: <LuChartColumn />,
        group: 'HỌC TẬP',
        roles: [ROLE.STUDENT],
        permission: toPageViewPermission(PAGE_RESOURCES.ANALYTICS),
    },
    {
        // Cây điều kiện môn của cả chương trình (03/12); tính năng lớn nên trang riêng.
        key: 'student.skill-tree',
        label: 'Cây môn học',
        path: '/skill-tree',
        icon: <LuNetwork />,
        group: 'HỌC TẬP',
        roles: [ROLE.STUDENT],
        permission: toPageViewPermission(PAGE_RESOURCES.SKILL_TREE),
    },
    {
        key: 'account.profile',
        label: 'Hồ sơ cá nhân',
        path: '/profile',
        icon: <LuUserRound />,
        group: 'TÀI KHOẢN',
        roles: [ROLE.STUDENT],
        permission: toPageViewPermission(PAGE_RESOURCES.PROFILE),
    },
    {
        key: 'admin.curricula',
        label: 'Chương trình đào tạo',
        path: '/admin/curricula',
        icon: <LuLayoutGrid />,
        group: 'QUẢN TRỊ',
        roles: [ROLE.ADMIN],
        permission: toPageViewPermission(PAGE_RESOURCES.ADMIN_CURRICULA),
    },
    {
        key: 'admin.courses',
        label: 'Quản lý môn học',
        path: '/admin/courses',
        icon: <LuGraduationCap />,
        group: 'QUẢN TRỊ',
        roles: [ROLE.ADMIN],
        permission: toPageViewPermission(PAGE_RESOURCES.ADMIN_COURSES),
    },
];

/** Lọc menu theo role + quyền của người dùng hiện tại. */
export const filterSidebarMenu = (
    items: NavItem[],
    canView: (item: NavItem) => boolean,
): NavItem[] => items
    .filter(canView)
    .map(item => ({ ...item, children: item.children?.filter(canView) }));
