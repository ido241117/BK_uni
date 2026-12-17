import { Link } from 'react-router';

/** Biểu tượng bong bóng mặt cười của Pods (cùng path SVG với `Pods/frontend`). */
export const LogoMark = ({ className = 'brand-mark' }: { className?: string }) => (
    <span className={className} aria-hidden="true">
        <svg viewBox="0 0 32 32">
            <path d="M6 18C4 12 8 5 15 6c7 0 11 5 10 12-1 6-7 10-13 8-2 0-4 0-6 2l1-5C6 21 6 19 6 18Z" />
            <path d="M11 15h.1m8 0h.1m-6 4c2 2 4 2 6 0" />
        </svg>
    </span>
);

interface LogoProps {
    /** Ẩn chữ "pods" (sidebar thu gọn). */
    compact?: boolean;
    to?: string;
}

/** Logo Pods: biểu tượng + chữ "pods", bấm về trang chủ. */
export const Logo = ({ compact = false, to = '/' }: LogoProps) => (
    <Link to={to} className="brand" aria-label="Pods trang chủ">
        <LogoMark />
        {!compact && <span className="brand-word">pods</span>}
    </Link>
);

export default Logo;
