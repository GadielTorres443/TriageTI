/**
 * Layout padre de todas las páginas del Panel Admin (/admin/*).
 */
import { createFileRoute } from '@tanstack/react-router';
import { AdminShellLayout } from '~components/CustomAppBar';

export const Route = createFileRoute('/admin')({
    component: AdminShellLayout,
});

export default AdminShellLayout;
