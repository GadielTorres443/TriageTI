/**
 * Funciones auxiliares puras de filtrado, normalización y etiquetas de dominio de tickets.
 */
import type {
    Ticket,
    TicketCategory,
    TicketFilterTab,
    TicketPriority,
    TicketStatus,
} from '~types';

export const PRIORITY_LABELS: Record<TicketPriority, string> = {
    critica: 'Crítica',
    alta: 'Alta',
    media: 'Media',
    baja: 'Baja',
};

export const CATEGORY_LABELS: Record<TicketCategory, string> = {
    seguridad: 'Seguridad',
    red: 'Red',
    servidores: 'Servidores',
    cuentas: 'Cuentas',
    correo: 'Correo',
    equipos: 'Equipos',
};

export const STATUS_LABELS: Record<TicketStatus, string> = {
    abierto: 'Abierto',
    'en curso': 'En curso',
    resuelto: 'Resuelto',
};

const SLA_MINUTES_BY_PRIORITY: Record<TicketPriority, number> = {
    critica: 15,
    alta: 60,
    media: 240,
    baja: 1440,
};

export interface SlaInfo {
    label: string;
    tone: 'ok' | 'warn' | 'breached' | 'closed';
}

export function calculateSlaStatus(
    createdIso: string,
    priority: TicketPriority,
    status: TicketStatus,
): SlaInfo {
    if (status === 'resuelto') {
        return { label: 'Cerrado', tone: 'closed' };
    }
    const createdMs = Date.parse(createdIso);
    if (Number.isNaN(createdMs)) {
        return { label: 'SLA activo', tone: 'ok' };
    }
    const targetMin = SLA_MINUTES_BY_PRIORITY[priority] ?? 240;
    const elapsedMin = Math.max(0, Math.floor((Date.now() - createdMs) / 60000));
    const remainingMin = targetMin - elapsedMin;

    const formatDuration = (mins: number): string => {
        const abs = Math.abs(mins);
        if (abs < 60) {
            return `${abs}m`;
        }
        const h = Math.floor(abs / 60);
        const m = abs % 60;
        return m > 0 ? `${h}h ${m}m` : `${h}h`;
    };

    if (remainingMin < 0) {
        return { label: `SLA vencido +${formatDuration(remainingMin)}`, tone: 'breached' };
    }
    if (remainingMin <= Math.max(5, Math.floor(targetMin * 0.25))) {
        return { label: `SLA ${formatDuration(remainingMin)}`, tone: 'warn' };
    }
    return { label: `SLA ${formatDuration(remainingMin)}`, tone: 'ok' };
}

function normalizeSearch(value: string): string {
    return value
        .toLowerCase()
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '');
}

export function filterTickets(
    tickets: Ticket[],
    tab: TicketFilterTab,
    searchTerm: string,
): Ticket[] {
    const byTab = tickets.filter((ticket) => {
        if (tab === 'pendientes') {
            return ticket.estado !== 'resuelto';
        }
        if (tab === 'todos') {
            return true;
        }
        return ticket.estado === tab;
    });

    const trimmed = searchTerm.trim();
    if (!trimmed) {
        return byTab;
    }

    const query = normalizeSearch(trimmed);
    return byTab.filter((ticket) => {
        const haystack = normalizeSearch(
            [
                ticket.id,
                ticket.titulo_resumen,
                ticket.descripcion,
                ticket.solicitante,
                ticket.categoria,
                ticket.regla_activada?.id ?? '',
            ].join(' '),
        );
        return haystack.includes(query);
    });
}
