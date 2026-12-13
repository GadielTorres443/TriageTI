/**
 * Hooks con Suspense y carga paralela (useSuspenseQueries) para reglas deterministas y salud del motor.
 */
import { useSuspenseQueries, useSuspenseQuery } from '@tanstack/react-query';
import type { UseSuspenseQueryResult } from '@tanstack/react-query';
import type { GuardrailRuleDefinition } from '~types';
import { rulesApi } from '../api/rulesApi';
import type { RulesAndHealthData } from '../types';

export function useSuspenseRules(): UseSuspenseQueryResult<GuardrailRuleDefinition[], Error> {
    return useSuspenseQuery<GuardrailRuleDefinition[], Error>({
        queryKey: ['rules'],
        queryFn: () => rulesApi.getRules(),
        staleTime: 10 * 60 * 1000,
        gcTime: 15 * 60 * 1000,
        refetchOnWindowFocus: false,
    });
}

export function useSuspenseRulesWithHealth(): RulesAndHealthData {
    const [rulesQuery, healthQuery] = useSuspenseQueries({
        queries: [
            {
                queryKey: ['rules'],
                queryFn: () => rulesApi.getRules(),
                staleTime: 10 * 60 * 1000,
            },
            {
                queryKey: ['health'],
                queryFn: () => rulesApi.getHealth(),
                staleTime: 60 * 1000,
            },
        ],
    });

    return {
        rules: rulesQuery.data,
        health: healthQuery.data,
    };
}
