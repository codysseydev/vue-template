import { flushPromises, mount } from '@vue/test-utils';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { appPlugins, at, jsonResponse } from '../../../test/support/helpers';

import HealthPage from './HealthPage.vue';

const fetchMock = vi.fn<typeof fetch>();
const report = { data: { app: 'Orders', environment: 'staging', database_reachable: true } };

function mountPage() {
  return mount(HealthPage, { global: { plugins: appPlugins() } });
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => {
  fetchMock.mockReset();
});

describe('HealthPage', () => {
  it('shows a named loading state under the heading while the report is on its way', () => {
    fetchMock.mockReturnValue(new Promise(() => undefined));

    const wrapper = mountPage();

    expect(wrapper.get('h1').text()).toBe('API health');
    expect(wrapper.get('[role="status"]').attributes('aria-label')).toBe('Loading API health');
  });

  it('shows the report once the API answers', async () => {
    fetchMock.mockResolvedValue(jsonResponse(report));

    const wrapper = mountPage();
    await flushPromises();

    expect(wrapper.text()).toContain('Orders on staging: database reachable');
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    expect(at(fetchMock.mock.calls, 0)[0]).toBe('http://api.test/api/health/status');
  });

  it('shows an error with a retry, and the report after the retry succeeds', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ message: 'SQLSTATE[HY000]' }, 500))
      .mockResolvedValueOnce(jsonResponse(report));

    const wrapper = mountPage();
    await flushPromises();

    const alert = wrapper.get('[role="alert"]');
    expect(alert.text()).toContain('Something went wrong. Please try again.');
    expect(alert.text()).not.toContain('SQLSTATE');

    await wrapper.get('button').trigger('click');
    await flushPromises();

    expect(wrapper.text()).toContain('Orders on staging: database reachable');
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('says the server could not be reached when no response arrives', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));

    const wrapper = mountPage();
    await flushPromises();

    expect(wrapper.get('[role="alert"]').text()).toContain('The server could not be reached.');
  });

  it('reports a reply of the wrong shape as an error', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ data: { app: 'Orders' } }));

    const wrapper = mountPage();
    await flushPromises();

    expect(wrapper.find('[role="alert"]').exists()).toBe(true);
    expect(wrapper.text()).not.toContain('Orders on');
  });

  it('opens and closes the details with the button that controls them', async () => {
    fetchMock.mockResolvedValue(jsonResponse(report));
    const wrapper = mountPage();
    await flushPromises();
    const toggle = wrapper.get('button[aria-controls="health-details"]');

    expect(toggle.attributes('aria-expanded')).toBe('false');
    expect(wrapper.find('#health-details').exists()).toBe(false);

    await toggle.trigger('click');

    expect(toggle.attributes('aria-expanded')).toBe('true');
    expect(wrapper.get('#health-details').text()).toContain('Environment');
    expect(wrapper.get('#health-details').text()).toContain('staging');
    expect(toggle.text()).toBe('Hide details');
  });

  it.each([
    ['app', 7],
    ['environment', null],
    ['database_reachable', 'no'],
  ])('reports a reply whose %s has the wrong type as an error', async (field, value) => {
    fetchMock.mockResolvedValue(jsonResponse({ data: { ...report.data, [field]: value } }));

    const wrapper = mountPage();
    await flushPromises();

    expect(wrapper.find('[role="alert"]').exists()).toBe(true);
    expect(wrapper.text()).not.toContain('database reachable');
  });

  it('disables each button that fetches again while the fetch is on its way', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(report))
      .mockResolvedValueOnce(jsonResponse({}, 500))
      .mockReturnValue(new Promise(() => undefined));
    const wrapper = mountPage();
    await flushPromises();
    const checkAgain = wrapper.get('button');

    await checkAgain.trigger('click');

    expect(checkAgain.attributes('disabled')).toBe('');

    await flushPromises();
    const tryAgain = wrapper.get('[role="alert"] button');
    expect(tryAgain.attributes('disabled')).toBeUndefined();

    await tryAgain.trigger('click');
    await flushPromises();

    expect(tryAgain.attributes('disabled')).toBe('');
  });

  it('aborts the request when the page is left', () => {
    fetchMock.mockReturnValue(new Promise(() => undefined));
    const wrapper = mountPage();
    const signal = at(fetchMock.mock.calls, 0)[1]?.signal;
    expect(signal?.aborted).toBe(false);

    wrapper.unmount();

    expect(signal?.aborted).toBe(true);
  });
});
