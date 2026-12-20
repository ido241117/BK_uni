import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import SkillTreePage from '@/pages/skill-tree';
import { CURRICULUM_ID, curriculum, curriculumCourses, groups, myCourses, profile, relations } from '@/test/fixtures';
import { api, ok, renderPage } from '@/test/render';
import { server } from '@/test/server';

describe('Progress: blocked courses (skill tree page)', () => {
    it('shows the condition that still blocks a course', async () => {
        server.use(
            api.get('/student-profiles/me', () => ok(profile)),
            api.get('/curricula', () => ok([curriculum])),
            api.get(`/curricula/${CURRICULUM_ID}`, () => ok(curriculum)),
            api.get(`/curricula/${CURRICULUM_ID}/courses`, () => ok(curriculumCourses)),
            api.get(`/curricula/${CURRICULUM_ID}/groups`, () => ok(groups)),
            api.get(`/curricula/${CURRICULUM_ID}/relations`, () => ok(relations)),
            // SY1001 passed, SY1002 still in progress: SY2001 (needs SY1002) is blocked.
            api.get('/student-courses/me', () => ok(myCourses)),
        );
        const { user } = renderPage(<SkillTreePage />);

        const blocked = await screen.findByRole('button', { name: /^SY2001 .*: Chưa đủ điều kiện$/ });
        expect(screen.getByRole('button', { name: /^SY1002 .*: Đang học$/ })).toBeInTheDocument();
        await user.click(blocked);
        expect(await screen.findByText('Còn thiếu: SY1002')).toBeInTheDocument();

        // A course whose conditions hold shows no missing condition.
        await user.click(screen.getByRole('button', { name: /^SY1002 .*: Đang học$/ }));
        expect(screen.queryByText(/^Còn thiếu:/)).not.toBeInTheDocument();
    });
});
