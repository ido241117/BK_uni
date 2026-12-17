import { theme as antdTheme, type ThemeConfig } from 'antd';

/**
 * Nguồn màu duy nhất cho cả antd token và CSS variable (`styles/tokens.css`).
 * Bảng màu tím lấy từ giao diện Pods (`Pods/frontend/styles.css`).
 */
export const BRAND = {
    primary: '#6e55c5',
    primaryDark: '#c1a8ff',
    hover: '#7c62d4',
    hoverDark: '#d2bfff',
    active: '#5a43a8',
    activeDark: '#a98be8',
    soft: '#f1ebff',
    softDark: '#42345f',
    softStrong: 'rgba(110, 85, 197, 0.22)',
    softStrongDark: 'rgba(193, 168, 255, 0.28)',
    contrast: '#ffffff',
    contrastDark: '#1d1630',
} as const;

export const SURFACE = {
    light: {
        page: '#f9f8fd',
        surface: '#ffffff',
        elevated: '#ffffff',
        subtle: '#faf8ff',
        chrome: '#ffffff',
        text: '#2c2643',
        textSecondary: '#726b87',
        textMuted: '#9d95ab',
        border: '#e9e3f5',
        borderStrong: '#ded6ef',
        rowHover: '#faf8ff',
        inverse: '#2c2643',
        inverseText: '#ffffff',
    },
    dark: {
        page: '#181422',
        surface: '#242033',
        elevated: '#292239',
        subtle: '#292239',
        chrome: '#201a2d',
        text: '#f4edff',
        textSecondary: '#c1b6d6',
        textMuted: '#9f93b5',
        border: '#453a5f',
        borderStrong: '#59436e',
        rowHover: '#2d2640',
        inverse: '#f4edff',
        inverseText: '#181422',
    },
} as const;

export const RADIUS = { sm: 12, md: 18, lg: 26 } as const;

export const FONT = {
    body: 'Nunito, system-ui, "Segoe UI", sans-serif',
    display: '"Plus Jakarta Sans", Nunito, system-ui, sans-serif',
} as const;

/**
 * Dựng theme antd từ token. Mọi trạng thái (default / hover / active / disabled)
 * đều do antd sinh ra từ các token này — không viết CSS tay cho từng trạng thái.
 */
export const buildAntdTheme = (isDark: boolean): ThemeConfig => {
    const palette = isDark ? SURFACE.dark : SURFACE.light;
    const primary = isDark ? BRAND.primaryDark : BRAND.primary;
    const primaryHover = isDark ? BRAND.hoverDark : BRAND.hover;
    const primaryActive = isDark ? BRAND.activeDark : BRAND.active;
    const soft = isDark ? BRAND.softDark : BRAND.soft;
    const softStrong = isDark ? BRAND.softStrongDark : BRAND.softStrong;

    return {
        algorithm: isDark ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
        token: {
            colorPrimary: primary,
            colorInfo: primary,
            colorLink: isDark ? BRAND.primaryDark : '#795abc',
            colorLinkHover: primaryHover,
            colorLinkActive: primaryActive,
            // Màu preset "blue"/"geekblue" (Tag, Badge…) đổi sang tím để không lệch tông Pods.
            blue: '#7a5fd0',
            geekblue: '#5b4bc4',
            colorSuccess: isDark ? '#6fcf97' : '#2f9e62',
            colorWarning: isDark ? '#f2b45a' : '#d98300',
            colorError: isDark ? '#ff8fa3' : '#bb4a68',
            borderRadius: RADIUS.sm,
            borderRadiusLG: 16,
            borderRadiusSM: 8,
            controlHeight: 42,
            controlHeightLG: 48,
            fontFamily: FONT.body,
            fontSize: 14,
            colorBgBase: palette.page,
            colorBgLayout: palette.page,
            colorBgContainer: palette.surface,
            colorBgElevated: palette.elevated,
            colorText: palette.text,
            colorTextHeading: palette.text,
            colorTextSecondary: palette.textSecondary,
            colorTextTertiary: palette.textMuted,
            colorTextPlaceholder: isDark ? '#8b7fa3' : '#aaa1b9',
            colorBorder: palette.borderStrong,
            colorBorderSecondary: palette.border,
            colorFillAlter: palette.subtle,
            controlItemBgActive: soft,
            controlItemBgHover: palette.subtle,
            boxShadowSecondary: isDark
                ? '0 16px 42px rgba(0, 0, 0, 0.35)'
                : '0 14px 38px rgba(91, 72, 151, 0.12)',
        },
        components: {
            Button: {
                fontWeight: 800,
                primaryShadow: 'none',
                defaultShadow: 'none',
                dangerShadow: 'none',
                defaultBg: palette.surface,
                defaultBorderColor: palette.border,
                defaultColor: palette.text,
                defaultHoverBg: palette.subtle,
                defaultHoverColor: primary,
                defaultHoverBorderColor: palette.borderStrong,
            },
            Input: {
                activeBorderColor: primary,
                hoverBorderColor: palette.borderStrong,
                activeShadow: `0 0 0 3px ${softStrong}`,
                colorBgContainer: palette.subtle,
                paddingBlock: 9,
            },
            InputNumber: {
                activeBorderColor: primary,
                hoverBorderColor: palette.borderStrong,
                activeShadow: `0 0 0 3px ${softStrong}`,
                colorBgContainer: palette.subtle,
            },
            Select: {
                optionSelectedBg: soft,
                optionActiveBg: palette.subtle,
                optionSelectedFontWeight: 800,
                activeBorderColor: primary,
                hoverBorderColor: palette.borderStrong,
                activeOutlineColor: softStrong,
                colorBgContainer: palette.subtle,
            },
            Card: {
                colorBgContainer: palette.surface,
                colorBorderSecondary: palette.border,
                borderRadiusLG: RADIUS.md,
                paddingLG: 24,
                headerFontSize: 16,
            },
            Table: {
                headerBg: palette.subtle,
                headerColor: palette.textSecondary,
                headerSplitColor: 'transparent',
                // Màu đặc, không dùng rgba: cột `fixed` cần nền đục, nếu không chữ của cột cuộn bên dưới sẽ lộ qua khi hover.
                rowHoverBg: palette.rowHover,
                borderColor: palette.border,
                headerBorderRadius: 16,
                cellPaddingBlock: 12,
                cellPaddingInline: 16,
            },
            Tabs: {
                inkBarColor: isDark ? '#c7a5ff' : '#9170e4',
                itemColor: isDark ? '#d6c6eb' : '#654f86',
                itemSelectedColor: isDark ? '#ecdfff' : '#6d46bb',
                itemHoverColor: isDark ? '#ecdfff' : '#744cbd',
                itemActiveColor: isDark ? '#ecdfff' : '#6d46bb',
                titleFontSize: 14,
                horizontalItemPadding: '10px 15px',
                horizontalItemGutter: 6,
                cardBg: palette.subtle,
            },
            Segmented: {
                itemSelectedBg: palette.surface,
                itemSelectedColor: primary,
                trackBg: isDark ? '#1d1829' : '#f1ebff',
            },
            Tag: {
                defaultBg: soft,
                defaultColor: isDark ? '#e5d1ff' : '#866bb8',
            },
            Menu: {
                itemBorderRadius: 13,
                itemHeight: 44,
                itemMarginInline: 0,
                itemSelectedBg: soft,
                itemSelectedColor: isDark ? '#e1cfff' : '#7154bd',
                itemColor: palette.textSecondary,
                itemHoverColor: primary,
                itemHoverBg: palette.subtle,
                itemActiveBg: soft,
                groupTitleColor: isDark ? '#a99cc2' : '#a196b8',
                groupTitleFontSize: 11,
                subMenuItemBg: 'transparent',
                iconSize: 17,
                collapsedIconSize: 18,
            },
            Layout: {
                bodyBg: palette.page,
                headerBg: palette.chrome,
                siderBg: palette.chrome,
            },
            Modal: {
                contentBg: palette.elevated,
                headerBg: palette.elevated,
                borderRadiusLG: 22,
            },
            Drawer: {
                colorBgElevated: palette.elevated,
            },
            Form: {
                labelColor: palette.text,
                labelFontSize: 14,
                verticalLabelPadding: '0 0 7px',
            },
            Switch: {
                colorPrimary: primary,
                colorPrimaryHover: primaryHover,
            },
            Pagination: {
                itemActiveBg: soft,
            },
            Alert: {
                borderRadiusLG: 14,
            },
        },
    };
};
