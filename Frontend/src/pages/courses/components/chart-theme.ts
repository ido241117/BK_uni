import { useMemo } from 'react';
import { useAppTheme } from '@/contexts';

/*
 * Theme và bảng màu dùng chung cho biểu đồ @ant-design/plots (trang chi tiết môn, trang Phân tích).
 * Canvas không đọc được biến CSS nên màu được truyền dạng hex; giá trị khớp token `--viz-*` trong styles/components.css.
 * Màu đã kiểm tra tách biệt cho người mù màu ở cả hai chế độ sáng/tối.
 */

const SERIES_COLOR = {
    done: { light: '#2a78d6', dark: '#3987e5' },
    remaining: { light: '#e8e8ea', dark: '#2a2f37' },
} as const;

/** Bảng màu phân loại 8 màu theo thứ tự cố định, cho dữ liệu không phải trạng thái (vd thành phần điểm). */
const CATEGORICAL = {
    light: ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#008300', '#6250d6', '#e34948'],
    dark: ['#3987e5', '#d95926', '#199e70', '#c98500', '#d55181', '#008300', '#9085e9', '#e66767'],
};

export const useChartTheme = () => {
    const { isDark } = useAppTheme();
    return useMemo(() => {
        const mode = isDark ? 'dark' : 'light';
        return {
            isDark,
            // Nền trong suốt để chart ăn theo màu Card.
            theme: { type: isDark ? 'classicDark' : 'classic', view: { viewFill: 'transparent' } },
            categorical: CATEGORICAL[mode],
            seriesColor: (key: keyof typeof SERIES_COLOR) => SERIES_COLOR[key][mode],
            surface: isDark ? '#141414' : '#ffffff',
            // Chữ vẽ tay trên canvas (annotation) không theo theme của chart: khớp `--text-primary`.
            text: isDark ? '#f5f5f7' : '#1d1d1f',
        };
    }, [isDark]);
};
