<script setup lang="ts">
import { storeToRefs } from 'pinia';

import { describeApiError } from '../../api/errors';
import AppButton from '../../components/AppButton.vue';
import ErrorState from '../../components/ErrorState.vue';
import LoadingState from '../../components/LoadingState.vue';

import HealthDetails from './components/HealthDetails.vue';
import HealthReport from './components/HealthReport.vue';
import { useHealthStore } from './healthStore';
import { useHealthQuery } from './useHealthQuery';

const DETAILS_ID = 'health-details';

const { data, error, isPending, isError, isFetching, refetch } = useHealthQuery();
const store = useHealthStore();
const { isDetailsOpen } = storeToRefs(store);
</script>

<template>
  <section aria-labelledby="health-heading" class="flex flex-col gap-4">
    <h1 id="health-heading">API health</h1>

    <LoadingState v-if="isPending" label="Loading API health" />

    <ErrorState v-else-if="isError" :message="describeApiError(error)">
      <div class="flex flex-wrap items-center gap-3">
        <AppButton :disabled="isFetching" @click="refetch()">Try again</AppButton>
        <p v-if="isFetching" role="status" class="text-muted">Checking</p>
      </div>
    </ErrorState>

    <template v-else-if="data">
      <HealthReport :health="data" />
      <div class="flex flex-wrap items-center gap-3">
        <AppButton :disabled="isFetching" @click="refetch()">Check again</AppButton>
        <AppButton
          variant="secondary"
          :aria-expanded="isDetailsOpen"
          :aria-controls="DETAILS_ID"
          @click="store.toggleDetails()"
        >
          {{ isDetailsOpen ? 'Hide details' : 'Show details' }}
        </AppButton>
        <p v-if="isFetching" role="status" class="text-muted">Checking</p>
      </div>
      <HealthDetails v-if="isDetailsOpen" :id="DETAILS_ID" :health="data" />
    </template>
  </section>
</template>
