/**
 * Canal de sincronización instantánea entre pestañas del mismo navegador (Portal Usuario <-> Panel Admin).
 * Combina BroadcastChannel con evento 'storage' de respaldo para latencia < 50ms entre pestañas.
 */

const CHANNEL_NAME = 'triageti_realtime_sync_v1';
const STORAGE_PING_KEY = 'TRIAGE_REALTIME_PING';

export interface RealtimeSyncEvent {
    type: 'TICKETS_UPDATED';
    timestamp: number;
}

export function broadcastTicketsUpdated(): void {
    const payload: RealtimeSyncEvent = {
        type: 'TICKETS_UPDATED',
        timestamp: Date.now(),
    };

    try {
        if (typeof BroadcastChannel !== 'undefined') {
            const channel = new BroadcastChannel(CHANNEL_NAME);
            channel.postMessage(payload);
            channel.close();
        }
    } catch {
        // Ignorar si el entorno restringe BroadcastChannel
    }

    try {
        localStorage.setItem(STORAGE_PING_KEY, String(payload.timestamp));
    } catch {
        // Ignorar si localStorage está bloqueado
    }
}

export function subscribeToTicketsUpdates(onUpdate: () => void): () => void {
    let channel: BroadcastChannel | null = null;

    try {
        if (typeof BroadcastChannel !== 'undefined') {
            channel = new BroadcastChannel(CHANNEL_NAME);
            channel.onmessage = (event: MessageEvent<unknown>): void => {
                if (
                    typeof event.data === 'object' &&
                    event.data !== null &&
                    'type' in event.data &&
                    (event.data as { type: unknown }).type === 'TICKETS_UPDATED'
                ) {
                    onUpdate();
                }
            };
        }
    } catch {
        channel = null;
    }

    const handleStorage = (event: StorageEvent): void => {
        if (event.key === STORAGE_PING_KEY && event.newValue) {
            onUpdate();
        }
    };

    window.addEventListener('storage', handleStorage);

    return (): void => {
        window.removeEventListener('storage', handleStorage);
        if (channel) {
            channel.close();
        }
    };
}
