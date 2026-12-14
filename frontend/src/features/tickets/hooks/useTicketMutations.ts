/**
 * Mutaciones de creación y cambio de estado de tickets con actualización optimista,
 * rollback automático en caso de error y notificaciones vía useMuiSnackbar.
 */
import { useMutation, useQueryClient } from '@tanstack/react-query';
import type { UseMutationResult } from '@tanstack/react-query';
import { useMuiSnackbar } from '@/hooks/useMuiSnackbar';
import { broadcastTicketsUpdated } from '@/lib/realtimeSync';
import type { CreateTicketPayload, Ticket, TicketsListResponse } from '~types';
import { ticketsApi } from '../api/ticketsApi';
import { PRIORITY_LABELS, STATUS_LABELS } from '../helpers/ticketHelpers';
import type { UpdateTicketStatusVariables } from '../types';

function recomputeSummary(tickets: Ticket[]): TicketsListResponse['resumen'] {
    return {
        total: tickets.length,
        criticos_activos: tickets.filter(
            (t) => t.prioridad === 'critica' && t.estado !== 'resuelto',
        ).length,
        abiertos: tickets.filter((t) => t.estado === 'abierto').length,
        en_curso: tickets.filter((t) => t.estado === 'en curso').length,
        resueltos: tickets.filter((t) => t.estado === 'resuelto').length,
    };
}

export function useCreateTicket(): UseMutationResult<
    Ticket,
    Error,
    CreateTicketPayload
> {
    const queryClient = useQueryClient();
    const { showSuccess, showError } = useMuiSnackbar();

    return useMutation<Ticket, Error, CreateTicketPayload>({
        mutationFn: (payload: CreateTicketPayload) => ticketsApi.createTicket(payload),
        onSuccess: (createdTicket: Ticket): void => {
            queryClient.setQueryData<Ticket>(['ticket', createdTicket.id], createdTicket);
            void queryClient.invalidateQueries({ queryKey: ['tickets'] });
            broadcastTicketsUpdated();
            const prioLabel = PRIORITY_LABELS[createdTicket.prioridad] ?? createdTicket.prioridad;
            showSuccess(`Ticket ${createdTicket.id} registrado (Prioridad ${prioLabel})`);
        },
        onError: (error: Error): void => {
            showError(error.message || 'No fue posible registrar el ticket');
        },
    });
}

interface OptimisticContext {
    previousList?: TicketsListResponse;
    previousSingle?: Ticket;
}

export function useUpdateTicketStatus(): UseMutationResult<
    Ticket,
    Error,
    UpdateTicketStatusVariables,
    OptimisticContext
> {
    const queryClient = useQueryClient();
    const { showSuccess, showError } = useMuiSnackbar();

    return useMutation<Ticket, Error, UpdateTicketStatusVariables, OptimisticContext>({
        mutationFn: ({ ticketId, estado }: UpdateTicketStatusVariables) =>
            ticketsApi.updateTicketStatus(ticketId, estado),

        onMutate: async ({
            ticketId,
            estado,
        }: UpdateTicketStatusVariables): Promise<OptimisticContext> => {
            await queryClient.cancelQueries({ queryKey: ['tickets', 'list'] });
            await queryClient.cancelQueries({ queryKey: ['ticket', ticketId] });

            const previousList = queryClient.getQueryData<TicketsListResponse>([
                'tickets',
                'list',
            ]);
            const previousSingle = queryClient.getQueryData<Ticket>(['ticket', ticketId]);

            if (previousList) {
                const updatedTickets = previousList.tickets.map((item) =>
                    item.id === ticketId ? { ...item, estado } : item,
                );
                queryClient.setQueryData<TicketsListResponse>(['tickets', 'list'], {
                    tickets: updatedTickets,
                    resumen: recomputeSummary(updatedTickets),
                });
            }

            if (previousSingle) {
                queryClient.setQueryData<Ticket>(['ticket', ticketId], {
                    ...previousSingle,
                    estado,
                });
            }

            return { previousList, previousSingle };
        },

        onSuccess: (updatedTicket: Ticket): void => {
            queryClient.setQueryData<Ticket>(['ticket', updatedTicket.id], updatedTicket);
            broadcastTicketsUpdated();
            const statusText = STATUS_LABELS[updatedTicket.estado] ?? updatedTicket.estado;
            showSuccess(`${updatedTicket.id} actualizado a ${statusText}`);
        },

        onError: (
            error: Error,
            variables: UpdateTicketStatusVariables,
            context?: OptimisticContext,
        ): void => {
            if (context?.previousList) {
                queryClient.setQueryData(['tickets', 'list'], context.previousList);
            }
            if (context?.previousSingle) {
                queryClient.setQueryData(
                    ['ticket', variables.ticketId],
                    context.previousSingle,
                );
            }
            showError(error.message || 'No se pudo actualizar el estado del ticket');
        },

        onSettled: (
            _data: Ticket | undefined,
            _error: Error | null,
            variables: UpdateTicketStatusVariables,
        ): void => {
            void queryClient.invalidateQueries({ queryKey: ['tickets', 'list'] });
            void queryClient.invalidateQueries({ queryKey: ['ticket', variables.ticketId] });
        },
    });
}

interface UpdateNotesVariables {
    ticketId: string;
    notasTecnico: string;
}

export function useUpdateTicketNotes(): UseMutationResult<
    Ticket,
    Error,
    UpdateNotesVariables
> {
    const queryClient = useQueryClient();
    const { showSuccess, showError } = useMuiSnackbar();

    return useMutation<Ticket, Error, UpdateNotesVariables>({
        mutationFn: ({ ticketId, notasTecnico }: UpdateNotesVariables) =>
            ticketsApi.updateTicketNotes(ticketId, notasTecnico),
        onSuccess: (updatedTicket: Ticket): void => {
            queryClient.setQueryData<Ticket>(['ticket', updatedTicket.id], updatedTicket);
            void queryClient.invalidateQueries({ queryKey: ['tickets', 'list'] });
            broadcastTicketsUpdated();
            showSuccess(`Notas guardadas en ${updatedTicket.id}`);
        },
        onError: (error: Error): void => {
            showError(error.message || 'No se pudieron guardar las notas');
        },
    });
}

export function useSelfServiceResolve(): UseMutationResult<
    { id: string; estado: 'abierto' | 'en curso' | 'resuelto'; resuelto_por_usuario: boolean },
    Error,
    { ticketId: string; claveAutoservicio: string }
> {
    const queryClient = useQueryClient();
    const { showSuccess, showError } = useMuiSnackbar();

    return useMutation({
        mutationFn: ({ ticketId, claveAutoservicio }) =>
            ticketsApi.resolveBySelfService(ticketId, claveAutoservicio),
        onSuccess: (res): void => {
            void queryClient.invalidateQueries({ queryKey: ['tickets'] });
            broadcastTicketsUpdated();
            showSuccess(`Solicitud ${res.id} cerrada por autoservicio`);
        },
        onError: (error: Error): void => {
            showError(error.message || 'No se pudo cerrar la solicitud');
        },
    });
}

export function useResolveMassIncident(): UseMutationResult<
    { incidente_id: string; resueltos: number },
    Error,
    { incidenteId: string; notaResolucion?: string }
> {
    const queryClient = useQueryClient();
    const { showSuccess, showError } = useMuiSnackbar();

    return useMutation({
        mutationFn: ({ incidenteId, notaResolucion }) =>
            ticketsApi.resolveMassIncident(incidenteId, notaResolucion),
        onSuccess: (res): void => {
            void queryClient.invalidateQueries({ queryKey: ['tickets'] });
            broadcastTicketsUpdated();
            showSuccess(
                `Incidente ${res.incidente_id} cerrado (${res.resueltos} tickets resueltos)`,
            );
        },
        onError: (error: Error): void => {
            showError(error.message || 'No se pudo resolver el incidente masivo');
        },
    });
}
