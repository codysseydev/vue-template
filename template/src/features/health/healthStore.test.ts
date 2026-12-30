import { createPinia, setActivePinia } from 'pinia';
import { beforeEach, describe, expect, it } from 'vitest';

import { useHealthStore } from './healthStore';

beforeEach(() => {
  setActivePinia(createPinia());
});

describe('useHealthStore', () => {
  it('starts with the details closed', () => {
    expect(useHealthStore().isDetailsOpen).toBe(false);
  });

  it('opens and closes the details', () => {
    const store = useHealthStore();

    store.toggleDetails();
    expect(store.isDetailsOpen).toBe(true);

    store.toggleDetails();
    expect(store.isDetailsOpen).toBe(false);
  });
});
