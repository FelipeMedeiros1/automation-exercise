import http from 'k6/http';
import { check } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';
import { baseUrl } from './config.js';

export const registrations = new Counter('registrations');
const failures = new Rate('business_failures');
const latency = new Trend('endpoint_latency', true);

export function request(method, route, body, token, endpoint, expected = 200) {
  const response = http.request(method, `${baseUrl}${route}`, body ? JSON.stringify(body) : null, {
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    tags: { endpoint, name: endpoint }, timeout: '10s',
  });
  const ok = check(response, {
    [`${endpoint}: HTTP ${expected}`]: r => r.status === expected,
    [`${endpoint}: até 400 ms`]: r => r.timings.duration <= 400,
  });
  failures.add(!ok, { endpoint });
  latency.add(response.timings.duration, { endpoint });
  return response;
}

export function json(response) {
  try { return response.json(); } catch { return null; }
}
