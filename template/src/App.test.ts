import { flushPromises, mount } from '@vue/test-utils';
import { createMemoryHistory } from 'vue-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { appPlugins, jsonResponse } from '../test/support/helpers';

import App from './App.vue';
import { createAppRouter } from './router';

const fetchMock = vi.fn<typeof fetch>();

async function mountAt(path: string) {
  const router = createAppRouter(createMemoryHistory());
  await router.push(path);
  const wrapper = mount(App, { global: { plugins: [...appPlugins(), router] } });
  await flushPromises();
  return wrapper;
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock);
  fetchMock.mockResolvedValue(
    jsonResponse({ data: { app: 'Orders', environment: 'staging', database_reachable: true } }),
  );
});

afterEach(() => {
  fetchMock.mockReset();
});

describe('App', () => {
  it('renders one main landmark and one h1 on the health page', async () => {
    const wrapper = await mountAt('/');

    expect(wrapper.findAll('main')).toHaveLength(1);
    expect(wrapper.findAll('h1')).toHaveLength(1);
    expect(wrapper.get('h1').text()).toBe('API health');
  });

  it('renders one main landmark and one h1 on the not-found page', async () => {
    const wrapper = await mountAt('/missing');

    expect(wrapper.findAll('main')).toHaveLength(1);
    expect(wrapper.get('h1').text()).toBe('Page not found');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('offers a link past the header to the content', async () => {
    const wrapper = await mountAt('/');

    expect(wrapper.get('a[href="#main"]').text()).toBe('Skip to the content');
    expect(wrapper.get('main').attributes('id')).toBe('main');
  });
});
