export const baseUrl = (__ENV.BASE_URL || 'http://localhost:3000').replace(/\/$/, '');
export const mode = __ENV.MODE || 'smoke';
export const thinkTime = Number(__ENV.THINK_TIME || '1');
export const runId = __ENV.RUN_ID;
if (!runId) throw new Error('Defina RUN_ID único por execução ou use os scripts npm.');
if (!['smoke', 'closed', 'open'].includes(mode)) throw new Error('MODE inválido');
if (!Number.isFinite(thinkTime) || thinkTime < 0) throw new Error('THINK_TIME deve ser >= 0');

const thresholds = {
  checks: ['rate==1'],
  http_req_failed: ['rate<0.01'],
  http_req_duration: ['max<=400', 'p(95)<=400'],
  business_failures: ['rate==0'],
};
if (mode === 'open') {
  thresholds.dropped_iterations = ['count==0'];
  for (const endpoint of ['products', 'search']) {
    thresholds[`http_req_duration{endpoint:${endpoint}}`] = ['max<=400', 'p(95)<=400'];
    thresholds[`http_req_failed{endpoint:${endpoint}}`] = ['rate<0.01'];
  }
}
export const options = {
  thresholds,
  scenarios: mode === 'smoke' ? {
    smoke: { executor: 'shared-iterations', vus: 1, iterations: 1, exec: 'customer', maxDuration: '30s' },
  } : mode === 'closed' ? {
    customers: {
      executor: 'ramping-vus', exec: 'customer', startVUs: 0,
      stages: [{ duration: '10s', target: 5 }, { duration: '20s', target: 5 }, { duration: '10s', target: 0 }],
      gracefulRampDown: '10s',
    },
  } : {
    catalog: {
      executor: 'ramping-arrival-rate', exec: 'catalog', startRate: 1, timeUnit: '1s',
      preAllocatedVUs: 200, maxVUs: 300,
      stages: [{ duration: '10s', target: 10 }, { duration: '10s', target: 80 },
        { duration: '20s', target: 80 }, { duration: '10s', target: 0 }],
      gracefulStop: '10s',
    },
  },
};
