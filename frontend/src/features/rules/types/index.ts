import type { GuardrailRuleDefinition, HealthResponse } from '~types';

export interface RulesListResponse {
    reglas: GuardrailRuleDefinition[];
}

export interface AwsServiceItem {
    servicio: string;
    capa: string;
    responsabilidad: string;
}

export interface RulesAndHealthData {
    rules: GuardrailRuleDefinition[];
    health: HealthResponse;
}
