import { describe, expect, it } from 'vitest';

import { describeHealth, isHealthy } from './healthText';

const report = { app: 'Orders', environment: 'staging', database_reachable: true };

describe('describeHealth', () => {
  it('says the database is reachable', () => {
    expect(describeHealth(report)).toBe('Orders on staging: database reachable');
  });

  it('says the database is unreachable', () => {
    expect(describeHealth({ ...report, database_reachable: false })).toBe(
      'Orders on staging: database unreachable',
    );
  });
});

describe('isHealthy', () => {
  it('follows the database', () => {
    expect(isHealthy(report)).toBe(true);
    expect(isHealthy({ ...report, database_reachable: false })).toBe(false);
  });
});
