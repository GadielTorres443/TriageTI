/**
 * Hooks con useSuspenseQuery, sincronización en vivo (cada 4s incluso en pestañas en segundo plano)
 * y estrategia Cache-First para tickets individuales.
 */
import { useQueryClient, useSuspenseQuery } from '@tanstack/react-query';
import type { UseSuspenseQueryResult } from '@tanstack/react-query';
import { useAppStore } from '@/hooks/useAppStore';
import type { Ticket, TicketsListResponse } from '~types';
import { ticketsApi } from '../api/ticketsApi';

export function useSuspenseTicketsList(): UseSuspenseQueryResult<
    TicketsListResponse,
    Error
> {
    const liveRefreshEnabled = useAppStore((state) => state.liveRefreshEnabled);

    return useSuspenseQuery<TicketsListResponse, Error>({
        queryKey: ['tickets', 'list'],
        queryFn: () => ticketsApi.getTickets(),
        staleTime: 2000,
        gcTime: 10 * 60 * 1000,
        refetchOnWindowFocus: 'always',
        refetchOnReconnect: 'always',
        refetchInterval: liveRefreshEnabled ? 4000 : false,
        refetchIntervalInBackground: false,
    });
}

/**
 * Estrategia Cache-First: revisa primero la caché de la bandeja ['tickets', 'list']
 * para evitar una petición HTTP redundante si el ticket ya fue cargado en la lista.
 */
export function useSuspenseTicket(
    ticketId: string,
): UseSuspenseQueryResult<Ticket, Error> {
    const queryClient = useQueryClient();

    return useSuspenseQuery<Ticket, Error>({
        queryKey: ['ticket', ticketId],
        queryFn: async (): Promise<Ticket> => {
            const cachedList = queryClient.getQueryData<TicketsListResponse>([
                'tickets',
                'list',
            ]);

            if (cachedList?.tickets) {
                const match = cachedList.tickets.find((item) => item.id === ticketId);
                if (match) {
                    return match;
                }
            }

            return ticketsApi.getTicket(ticketId);
        },
        staleTime: 15 * 1000,
        gcTime: 10 * 60 * 1000,
        refetchOnWindowFocus: true,
    });
}
