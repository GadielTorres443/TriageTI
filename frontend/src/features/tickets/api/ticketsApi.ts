/**
 * Servicio centralizado de API para operaciones de tickets de TI.
 */
import apiClient from '@/lib/apiClient';
import type {
    CreateTicketPayload,
    PublicTicketStatus,
    PublicTicketStatusResponse,
    PublicTicketsByEmailResponse,
    SimilarSolutionsResponse,
    SingleTicketResponse,
    Ticket,
    TicketsListResponse,
    TicketStatus,
} from '~types';

export const ticketsApi = {
    /**
     * Obtiene la cola completa de tickets ordenada por prioridad (Admin)
     */
    getTickets: async (): Promise<TicketsListResponse> => {
        const { data } = await apiClient.get<TicketsListResponse>('/tickets');
        return data;
    },

    /**
     * Obtiene un ticket individual completo por ID (Admin)
     */
    getTicket: async (ticketId: string): Promise<Ticket> => {
        const { data } = await apiClient.get<SingleTicketResponse>(
            `/tickets/${encodeURIComponent(ticketId)}`,
        );
        return data.ticket;
    },

    /**
     * Consulta pública acotada del estado de un ticket para el usuario final
     */
    getPublicTicketStatus: async (ticketId: string): Promise<PublicTicketStatus> => {
        const { data } = await apiClient.get<PublicTicketStatusResponse>(
            `/tickets/${encodeURIComponent(ticketId)}/estado`,
        );
        return data.ticket;
    },

    /**
     * Consulta pública de todos los tickets asociados al correo de un usuario
     */
    getPublicTicketsByEmail: async (correo: string): Promise<PublicTicketStatus[]> => {
        const { data } = await apiClient.get<PublicTicketsByEmailResponse>(
            '/tickets/por-correo',
            { params: { correo: correo.trim().toLowerCase() } },
        );
        return data.tickets;
    },

    /**
     * Envía un nuevo reporte en lenguaje natural para análisis híbrido
     */
    createTicket: async (payload: CreateTicketPayload): Promise<Ticket> => {
        const { data } = await apiClient.post<SingleTicketResponse>('/tickets', payload);
        return data.ticket;
    },

    /**
     * Actualiza el estado operativo de un ticket (Admin)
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

    /**
     * Guarda notas internas del técnico en un ticket (Admin)
     */
    updateTicketNotes: async (
        ticketId: string,
        notasTecnico: string,
    ): Promise<Ticket> => {
        const { data } = await apiClient.patch<SingleTicketResponse>(
            `/tickets/${encodeURIComponent(ticketId)}`,
            { notas_tecnico: notasTecnico },
        );
        return data.ticket;
    },

    /**
     * Cierra el ticket automáticamente cuando los pasos de autoservicio resolvieron el problema
     */
    resolveBySelfService: async (
        ticketId: string,
        claveAutoservicio: string,
    ): Promise<{ id: string; estado: TicketStatus; resuelto_por_usuario: boolean }> => {
        const { data } = await apiClient.post<{
            ticket: { id: string; estado: TicketStatus; resuelto_por_usuario: boolean };
        }>(`/tickets/${encodeURIComponent(ticketId)}/autoservicio`, {
            clave_autoservicio: claveAutoservicio,
        });
        return data.ticket;
    },

    /**
     * Resuelve en bloque todos los tickets activos de un incidente masivo (Admin)
     */
    resolveMassIncident: async (
        incidenteId: string,
        notaResolucion?: string,
    ): Promise<{ incidente_id: string; resueltos: number }> => {
        const { data } = await apiClient.post<{
            incidente_id: string;
            resueltos: number;
        }>(`/incidentes/${encodeURIComponent(incidenteId)}/resolver`, {
            nota_resolucion: notaResolucion ?? '',
        });
        return data;
    },

    /**
     * Soluciones de tickets parecidos ya resueltos (Amazon Bedrock Titan Embeddings) (Admin)
     */
    getSimilarSolutions: async (ticketId: string): Promise<SimilarSolutionsResponse> => {
        const { data } = await apiClient.get<SimilarSolutionsResponse>(
            `/tickets/${encodeURIComponent(ticketId)}/similares`,
        );
        return data;
    },

    /**
     * Encuesta de satisfacción: el usuario valora la atención con la clave de su correo
     */
    rateTicket: async (
        ticketId: string,
        clave: string,
        util: boolean,
        comentario: string,
    ): Promise<void> => {
        await apiClient.post(`/tickets/${encodeURIComponent(ticketId)}/valoracion`, {
            clave,
            util,
            comentario,
        });
    },

    /**
     * Verifica la clave de administrador contra el backend sin requerir cabeceras CORS extra
     */
    verifyAdminToken: async (token: string): Promise<boolean> => {
        await apiClient.post('/admin/verify', { admin_token: token });
        return true;
    },
};
