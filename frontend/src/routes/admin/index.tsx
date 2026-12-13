/**
 * Página principal del Panel Admin (/admin) — Bandeja donde llegan los tickets.
 */
import React, { lazy } from 'react';
import { createFileRoute } from '@tanstack/react-router';
import { SuspenseLoader } from '~components/SuspenseLoader';
import type { TicketFilterTab } from '~types';

const SupportInboxView = lazy(() =>
    import('~features/tickets/components/SupportInboxView').then((module) => ({
        default: module.SupportInboxView,
    })),
);

const VALID_FILTERS: TicketFilterTab[] = [
    'pendientes',
    'abierto',
    'en curso',
    'resuelto',
    'todos',
];

interface AdminInboxSearch {
    ticketId?: string;
    filtro?: TicketFilterTab;
}

function validateAdminSearch(search: Record<string, unknown>): AdminInboxSearch {
    const rawTicketId =
        typeof search.ticketId === 'string' && search.ticketId.trim() !== ''
            ? search.ticketId.trim()
            : undefined;

    const rawFiltro =
        typeof search.filtro === 'string' &&
        VALID_FILTERS.includes(search.filtro as TicketFilterTab)
            ? (search.filtro as TicketFilterTab)
            : undefined;

    return {
        ticketId: rawTicketId,
        filtro: rawFiltro,
    };
}

function AdminInboxPage(): React.ReactElement {
    const { ticketId, filtro } = Route.useSearch();

    return (
        <SuspenseLoader minHeight='100vh'>
            <SupportInboxView initialTicketId={ticketId} initialFilter={filtro} />
        </SuspenseLoader>
    );
}

export const Route = createFileRoute('/admin/')({
    component: AdminInboxPage,
    validateSearch: validateAdminSearch,
});

export default AdminInboxPage;
