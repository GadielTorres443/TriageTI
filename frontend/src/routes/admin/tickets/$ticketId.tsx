/**
 * Ficha individual de un ticket en el Panel Admin (/admin/tickets/$ticketId).
 */
import React, { lazy } from 'react';
import { createFileRoute } from '@tanstack/react-router';
import { SuspenseLoader } from '~components/SuspenseLoader';

const SingleTicketDetailView = lazy(() =>
    import('~features/tickets/components/SingleTicketDetailView').then((module) => ({
        default: module.SingleTicketDetailView,
    })),
);

function AdminSingleTicketPage(): React.ReactElement {
    const { ticketId } = Route.useParams();

    return (
        <SuspenseLoader minHeight={480}>
            <SingleTicketDetailView ticketId={ticketId} />
        </SuspenseLoader>
    );
}

export const Route = createFileRoute('/admin/tickets/$ticketId')({
    component: AdminSingleTicketPage,
});

export default AdminSingleTicketPage;
