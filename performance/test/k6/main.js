import { check, fail, sleep } from 'k6';
import { SharedArray } from 'k6/data';
import exec from 'k6/execution';
import { options as config, runId, thinkTime } from './lib/config.js';
import { request, json, registrations } from './lib/api.js';

export const options = config;
const searches = new SharedArray('searches', () => JSON.parse(open('./data/searches.json')));
if (!searches.length) throw new Error('Massa de pesquisa vazia');

export function setup() {
  const status = request('GET', '/status', null, null, 'status');
  if (status.status !== 200) fail('API indisponível. Execute npm run api:start.');
  const login = request('POST', '/auth/login', {
    email: __ENV.ADMIN_EMAIL || 'admin@ecommerce.local',
    password: __ENV.ADMIN_PASSWORD || '123456',
  }, null, 'setup_login');
  const token = json(login)?.token;
  if (login.status !== 200 || !token) fail('Falha no login do setup');
  return { token };
}

export function customer(data) {
  const row = searches[exec.scenario.iterationInTest % searches.length];
  // O identificador da execução + VU + iteração evita repetir emails.
  const email = `k6-${runId}-${exec.vu.idInTest}-${exec.scenario.iterationInTest}@example.test`;
  const payload = { name: 'Cliente K6', email, password: 'Teste123456' };
  const registered = request('POST', '/auth/register', payload, null, 'register', 201);
  if (registered.status !== 201) return;
  registrations.add(1);
  const login = request('POST', '/auth/login', { email, password: payload.password }, null, 'login');
  const token = json(login)?.token;
  if (!check(token, { 'login retorna token': value => typeof value === 'string' && value.length > 0 })) return;
  const me = request('GET', '/users/me', null, token, 'profile');
  check(json(me), { 'perfil pertence ao usuário cadastrado': body => body?.email === email });
  request('GET', `/products/${row.productId}`, null, data.token, 'product_detail');
  sleep(thinkTime);
}

export function catalog() {
  const index = exec.scenario.iterationInTest;
  const row = searches[index % searches.length];
  const search = index % 2 === 1;
  const response = request('GET', search ? `/search/products?q=${encodeURIComponent(row.term)}&limit=10`
    : '/products?limit=10', null, null, search ? 'search' : 'products');
  check(json(response), { 'catálogo retorna itens': body => Array.isArray(body?.items) && body.items.length > 0 });
  // O executor controla as chegadas; não se usa sleep no modelo aberto.
}
