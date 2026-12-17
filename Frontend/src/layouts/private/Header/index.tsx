import { LuMoon, LuSun } from 'react-icons/lu';
import { Link, useNavigate } from 'react-router';
import { LogoMark } from '@/components';
import { useAppTheme } from '@/contexts';
import { useAsyncAction, useCurrentUser } from '@/hooks';
import { useAuthStore } from '@/stores';
import { useNavItems } from '../nav';

interface AppHeaderProps {
    /** Mobile không có sidebar nên hiện logo trên topbar. */
    showBrand?: boolean;
}

/** Topbar kiểu Pods: breadcrumb "Không gian học tập / <trang>", nút sáng/tối, email và đăng xuất. */
export const AppHeader = ({ showBrand = false }: AppHeaderProps) => {
    const account = useCurrentUser();
    const navigate = useNavigate();
    const { isDark, toggleMode } = useAppTheme();
    const signOut = useAuthStore(state => state.signOut);
    const { items, activePath } = useNavItems();
    const current = items.find(item => item.path === activePath);

    const logout = useAsyncAction(() => signOut(), {
        onSuccess: () => navigate('/login', { replace: true }),
    });

    const themeLabel = isDark ? 'Chuyển giao diện sáng' : 'Chuyển giao diện tối';

    return (
        <header className="app-topbar">
            {showBrand ? (
                <Link to="/" className="mobile-brand" aria-label="Pods trang chủ">
                    <LogoMark /> pods
                </Link>
            ) : (
                <div className="top-label">
                    Không gian học tập
                    {current && <><span aria-hidden="true">/</span>{current.label}</>}
                </div>
            )}

            <div className="header-actions">
                <button type="button" className="icon-button" onClick={toggleMode} aria-label={themeLabel} title={themeLabel}>
                    {isDark ? <LuSun /> : <LuMoon />}
                </button>
                {account?.email && <span className="account-email" title={account.email}>{account.email}</span>}
                <button
                    type="button"
                    className="quiet-button"
                    disabled={logout.loading}
                    onClick={() => void logout.run()}
                >
                    {logout.loading ? 'Đang thoát…' : 'Đăng xuất'}
                </button>
            </div>
        </header>
    );
};

export default AppHeader;
