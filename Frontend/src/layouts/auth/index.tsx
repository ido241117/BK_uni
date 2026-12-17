import { Outlet } from 'react-router';
import { LogoMark } from '@/components';
import TrialBanner from '../TrialBanner';

/** Trang đăng nhập/đăng ký theo kiểu Pods: một thẻ ở giữa trang, có logo bong bóng ở đầu thẻ. */
const AuthLayout = () => (
    <>
        <TrialBanner />
        <main className="login-gate">
            <section className="login-card">
                <LogoMark className="login-logo" />
                <Outlet />
                <p className="login-note">
                    Pods hỗ trợ lập kế hoạch học tập; kết quả không thay thế xác nhận chính thức của nhà trường.
                </p>
            </section>
        </main>
    </>
);

export default AuthLayout;
