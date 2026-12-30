import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';

import AppButton from './AppButton.vue';

describe('AppButton', () => {
  it('does not submit a form unless the caller asks for it', () => {
    expect(mount(AppButton).attributes('type')).toBe('button');
    expect(mount(AppButton, { props: { type: 'submit' } }).attributes('type')).toBe('submit');
  });
});
