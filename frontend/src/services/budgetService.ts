import { apiClient } from './api';
import { BudgetEstimateRequest, BudgetEstimateResponse } from '../types';

export const budgetService = {
  async estimateBudget(
    request: BudgetEstimateRequest,
    signal?: AbortSignal
  ): Promise<BudgetEstimateResponse> {
    const res = await apiClient.post<BudgetEstimateResponse>(
      '/budget/estimate',
      request,
      { signal }
    );
    return res.data;
  },
};
