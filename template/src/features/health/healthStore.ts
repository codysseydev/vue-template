import { defineStore } from 'pinia';
import { ref } from 'vue';

// View state of the health page. It holds no server data: the query cache does.
export const useHealthStore = defineStore('health', () => {
  const isDetailsOpen = ref(false);

  function toggleDetails(): void {
    isDetailsOpen.value = !isDetailsOpen.value;
  }

  return { isDetailsOpen, toggleDetails };
});
