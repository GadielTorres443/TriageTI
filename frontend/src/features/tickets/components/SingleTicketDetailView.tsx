/**
 * Vista individual de ticket dentro del Panel Admin (/admin/tickets/$ticketId).
 */
import React, { useCallback } from 'react';
import { Box, Paper } from '@mui/material';
import { useNavigate } from '@tanstack/react-router';
import { useSuspenseTicket } from '../hooks/useSuspenseTickets';
import { TicketDetailPanel } from './TicketDetailPanel';

interface SingleTicketDetailViewProps {
    /** ID del ticket */
    ticketId: string;
}

export const SingleTicketDetailView: React.FC<SingleTicketDetailViewProps> = ({
    ticketId,
}) => {
    const navigate = useNavigate();
    const { data: ticket } = useSuspenseTicket(ticketId);

    const handleBackToInbox = useCallback((): void => {
        void navigate({
            to: '/admin',
            search: { ticketId: ticket.id, filtro: 'todos' },
        });
    }, [navigate, ticket.id]);

    return (
        <Box sx={{ maxWidth: 940, mx: 'auto', px: { xs: 1.5, md: 3 }, py: 3 }}>
            <Paper sx={{ overflow: 'hidden' }}>
                <TicketDetailPanel
                    ticket={ticket}
                    showBackButton
                    onBack={handleBackToInbox}
                    hidePermalinkButton
                />
            </Paper>
        </Box>
    );
};

export default SingleTicketDetailView;
