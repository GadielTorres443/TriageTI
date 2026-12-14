import type { Ticket, TicketStatus } from '~types';

export interface TicketScenarioPreset {
    key: string;
    label: string;
    solicitante: string;
    correo_solicitante: string;
    descripcion: string;
}

export interface UpdateTicketStatusVariables {
    ticketId: string;
    estado: TicketStatus;
}

export type { Ticket };
