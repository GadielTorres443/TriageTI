/**
 * Fila memoizada (React.memo) de la bandeja del administrador con barra lateral de color por prioridad.
 */
import React, { useCallback } from 'react';
import { Box, Typography } from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { formatRelativeTime } from '@/lib/formatters';
import type { Ticket } from '~types';
import { calculateSlaStatus } from '../helpers/ticketHelpers';
import {
    CategoryBadge,
    PRIORITY_PALETTE,
    PriorityBadge,
    RuleCodeTag,
    StatusIndicator,
} from './PriorityBadge';

interface TicketQueueRowProps {
    /** Datos del ticket */
    ticket: Ticket;
    /** Indica si es el ticket activo */
    selected: boolean;
    /** Callback al seleccionar */
    onSelect: (ticketId: string) => void;
}

const rowStyles: Record<string, SxProps<Theme>> = {
    topLine: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 1,
        mb: 0.75,
    },
    badgesGroup: {
        display: 'flex',
        alignItems: 'center',
        gap: 0.65,
        flexWrap: 'wrap',
    },
    timeText: {
        fontFamily: MONO_FONT_FAMILY,
        fontSize: '0.7rem',
        color: 'text.secondary',
        whiteSpace: 'nowrap',
    },
    title: {
        fontSize: '0.86rem',
        fontWeight: 700,
        lineHeight: 1.35,
        mb: 0.75,
        display: '-webkit-box',
        WebkitLineClamp: 2,
        WebkitBoxOrient: 'vertical',
        overflow: 'hidden',
    },
    bottomLine: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 1,
    },
    requester: {
        fontSize: '0.75rem',
        color: 'text.secondary',
        overflow: 'hidden',
        textOverflow: 'ellipsis',
        whiteSpace: 'nowrap',
    },
};

export const TicketQueueRow = React.memo<TicketQueueRowProps>(
    function TicketQueueRow({ ticket, selected, onSelect }) {
        const handleClick = useCallback((): void => {
            onSelect(ticket.id);
        }, [onSelect, ticket.id]);

        const prioColors = PRIORITY_PALETTE[ticket.prioridad] ?? PRIORITY_PALETTE.baja;
        const sla = calculateSlaStatus(ticket.creado_en, ticket.prioridad, ticket.estado);
        const slaColor =
            sla.tone === 'breached'
                ? '#be123c'
                : sla.tone === 'warn'
                  ? '#c2410c'
                  : '#047857';

        return (
            <Box
                component='button'
                type='button'
                onClick={handleClick}
                sx={{
                    width: '100%',
                    textAlign: 'left',
                    appearance: 'none',
                    border: 'none',
                    borderBottom: '1px solid',
                    borderColor: 'divider',
                    borderLeft: '4px solid',
                    borderLeftColor: prioColors.bar,
                    px: 2,
                    py: 1.65,
                    cursor: 'pointer',
                    fontFamily: 'inherit',
                    backgroundColor: selected ? '#eef2ff' : 'background.paper',
                    opacity: ticket.estado === 'resuelto' ? 0.72 : 1,
                    transition: 'background-color 0.12s ease',
                    '&:hover': {
                        backgroundColor: selected ? '#eef2ff' : '#f8fafc',
                    },
                }}
            >
                <Box sx={rowStyles.topLine}>
                    <Box sx={rowStyles.badgesGroup}>
                        <PriorityBadge priority={ticket.prioridad} />
                        <CategoryBadge category={ticket.categoria} />
                        {ticket.regla_activada && (
                            <RuleCodeTag ruleId={ticket.regla_activada.id} />
                        )}
                        {ticket.incidente_masivo && (
                            <RuleCodeTag ruleId={ticket.incidente_masivo.id} />
                        )}
                    </Box>
                    <Typography component='span' sx={rowStyles.timeText}>
                        {formatRelativeTime(ticket.creado_en)}
                    </Typography>
                </Box>

                <Typography sx={rowStyles.title} color='text.primary'>
                    {ticket.titulo_resumen}
                </Typography>

                <Box sx={rowStyles.bottomLine}>
                    <Typography component='span' sx={rowStyles.requester}>
                        {ticket.solicitante}
                    </Typography>
                    <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75 }}>
                        {sla.tone !== 'closed' && (
                            <Typography
                                component='span'
                                sx={{
                                    fontFamily: MONO_FONT_FAMILY,
                                    fontSize: '0.67rem',
                                    fontWeight: 700,
                                    color: slaColor,
                                    whiteSpace: 'nowrap',
                                }}
                            >
                                {sla.label}
                                {ticket.sla_escalado ? ' · ESCALADO' : ''}
                            </Typography>
                        )}
                        {ticket.valoracion && (
                            <Typography component='span' title='Valoración del usuario' sx={{ fontSize: '0.8rem' }}>
                                {ticket.valoracion.util ? '👍' : '👎'}
                            </Typography>
                        )}
                        <StatusIndicator status={ticket.estado} />
                    </Box>
                </Box>
            </Box>
        );
    },
);

export default TicketQueueRow;
