/**
 * Utilidades de formato de fechas relativas y marcas de tiempo legibles.
 */

export function formatRelativeTime(isoDate: string): string {
    if (!isoDate) {
        return '';
    }
    const parsed = new Date(isoDate);
    if (Number.isNaN(parsed.getTime())) {
        return '';
    }
    const diffMinutes = Math.floor((Date.now() - parsed.getTime()) / 60000);
    if (diffMinutes < 1) {
        return 'ahora';
    }
    if (diffMinutes < 60) {
        return `${diffMinutes}m`;
    }
    const diffHours = Math.floor(diffMinutes / 60);
    if (diffHours < 24) {
        return `${diffHours}h`;
    }
    return parsed.toLocaleDateString('es-MX', {
        day: '2-digit',
        month: 'short',
    });
}

export function formatFullDateTime(isoDate: string): string {
    if (!isoDate) {
        return '';
    }
    const parsed = new Date(isoDate);
    if (Number.isNaN(parsed.getTime())) {
        return isoDate;
    }
    return parsed.toLocaleString('es-MX', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
    });
}
