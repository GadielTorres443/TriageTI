/**
 * Servicio centralizado de API para operaciones de tickets de TI.
 * Sigue estrictamente el formato de rutas directas (/tickets, /tickets/:id) sin prefijo /api/.
 */
import apiClient from '@/lib/apiClient';
import type {
    CreateTicketPayload,
    SingleTicketResponse,
    Ticket,
    TicketsListResponse,
    TicketStatus,
} from '~types';

export const ticketsApi = {
    /**
     * Obtiene la cola completa de tickets ordenada por prioridad junto con su resumen
     */
    getTickets: async (): Promise<TicketsListResponse> => {
        const { data } = await apiClient.get<TicketsListResponse>('/tickets');
        return data;
    },

    /**
     * Obtiene un ticket individual por su identificador (ej. TI-8F4A2C19)
     */
    getTicket: async (ticketId: string): Promise<Ticket> => {
        const { data } = await apiClient.get<SingleTicketResponse>(
            `/tickets/${encodeURIComponent(ticketId)}`,
        );
        return data.ticket;
    },

    /**
     * Envía un nuevo reporte en lenguaje natural para análisis híbrido (Bedrock + Reglas)
     */
    createTicket: async (payload: CreateTicketPayload): Promise<Ticket> => {
        const { data } = await apiClient.post<SingleTicketResponse>('/tickets', payload);
        return data.ticket;
    },

    /**
     * Actualiza el estado operativo de un ticket (abierto | en curso | resuelto)
     */
    updateTicketStatus: async (
        ticketId: string,
        estado: TicketStatus,
    ): Promise<Ticket> => {
        const { data } = await apiClient.patch<SingleTicketResponse>(
            `/tickets/${encodeURIComponent(ticketId)}`,
            { estado },
        );
        return data.ticket;
    },
};
