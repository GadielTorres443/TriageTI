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
