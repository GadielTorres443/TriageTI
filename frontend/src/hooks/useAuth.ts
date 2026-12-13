/**
 * Hook estándar de usuario actual conforme a common-patterns.md.
 */
import { useMemo } from 'react';
import type { CurrentUser } from '~types/common';

export function useAuth(): { user: CurrentUser } {
    const user = useMemo<CurrentUser>(
        () => ({
            id: 'op-guardia-01',
            email: 'guardia.ti@empresa.local',
            username: 'Guardia TI',
            roles: ['soporte_n2', 'seguridad'],
        }),
        [],
    );

    return { user };
}
