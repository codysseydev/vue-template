# {{PRODUCT_NAME}} Architecture

{{PRODUCT_PITCH}}

This file covers how the frontend code is laid out. The backend API has its own repository and its own architecture notes.

## Premise

- The app is a single-page app: the frontend of a separate API with its own cookie auth. There is no server code.
- Components use the Composition API with `<script setup lang="ts">`. No Options API and no `defineComponent`.
- Every API path lives in `src/api/routes.ts`, and one client sends every request.
- Server data lives in the TanStack Query cache. A Pinia store holds view state only.

## Layout

```
index.html                 the shell page, with a marker that vite/siteHead.ts fills
src/
  main.ts                  creates the app and installs Pinia, Query and the router
  App.vue                  the shell: header and the one <main>
  styles.css               Tailwind, the design tokens and the global rules
  api/                     routes.ts, client.ts, errors.ts, csrf.ts, queryClient.ts
  config/                  env.ts, envSchema.ts, product.json
  router/                  the route table
  features/<name>/         one folder per feature
  components/              UI shared by features (AppButton, ErrorState, LoadingState)
  pages/                   pages that belong to no feature (not found)
test/                      the guard test and shared test helpers
e2e/                       Playwright tests and the API stub
tools/vue-tsc/             the isolated package that runs vue-tsc
vite/                      the Vite plugin for the document head
docs/                      this folder
```

A folder exists only while something lives in it. Tests sit beside the file they test, as `<file>.test.ts`.

## A feature folder

```
src/features/<name>/
  <Name>Page.vue           the entry component, loaded by the router
  components/              components that only this feature uses
  <name>Service.ts         the API calls, the only importers of apiClient
  <name>Schema.ts          the Zod schemas of the API replies and the types made from them
  use<Name>Query.ts        the TanStack Query composable
  <name>Store.ts           the Pinia store, for view state
```

Add the other files the feature needs next to them. A feature imports another feature only through a pair on an allowed list, and the list starts empty.

## From page to API

```
src/features/<name>/<Name>Page.vue
  -> use<Name>Query.ts           the composable
  -> <name>Service.ts            one function for one API call
  -> src/api/client.ts           credentials, CSRF, the reply schema
  -> src/api/routes.ts           the path
```

A page renders states and holds no request code. A service owns one API call. Only a service imports `apiClient`, and only `routes.ts` spells out an `/api/` path.

## When a call fails

The client throws an `ApiError` (`src/api/errors.ts`) with a `kind`:

| Kind               | Meaning                                                             |
| ------------------ | ------------------------------------------------------------------- |
| `network`          | No full response arrived. `status` is 0 and `cause` is the failure. |
| `http`             | The API answered with a failure status.                             |
| `invalid-response` | The API answered 2xx with a body that does not match the schema.    |

A cancelled call is not a failure. A plain `abort()` of the caller's signal rejects with an `AbortError`, which the client passes through as it is, and `isAbortError` in `src/api/errors.ts` recognises it.

For an `http` error the API's JSON body is kept in `error.body`: `message`, an optional snake_case `code`, and `errors`, the map of field to messages that a 422 carries. Each part is read on its own, so a malformed `errors` does not lose a valid `code`.

`describeApiError(error)` returns the sentence a screen shows. The API's `message` is for logs and is never shown. A reply is parsed once, in the client, with the Zod schema that the caller passes, so a service gets a typed value or an error.

After a 419 the client fetches a fresh CSRF cookie once and replays the request. A second 419 rejects. When the cookie request itself answers with a failure status, the client throws an `http` error with that status and does not replay. A CSRF cookie that cannot be decoded counts as no cookie.

Queries do not retry a 4xx or a cancelled call, and retry other failures twice (`src/api/queryClient.ts`), so a failed page shows its error state within about two seconds. The error state has a retry button.

## Forms

TanStack Form and Zod are installed, and no form ships with the template. This is the pattern: the Zod schema checks the values in the browser, and `onSubmitAsync` sends them and maps a 422 onto the fields. Add the path to `src/api/routes.ts` first (`clients: { list: '/api/clients' }` here).

```vue
<!-- src/features/clients/ClientForm.vue -->
<script setup lang="ts">
import { useForm } from '@tanstack/vue-form';
import * as z from 'zod';

import { apiClient } from '../../api/client';
import { ApiError } from '../../api/errors';
import { API_ROUTES } from '../../api/routes';
import AppButton from '../../components/AppButton.vue';

const clientSchema = z.object({
  name: z.string().min(1, 'Enter a name.'),
  email: z.email('Enter a valid email address.'),
});

const form = useForm({
  defaultValues: { name: '', email: '' },
  validators: {
    // The schema checks the values in the browser before anything is sent.
    onSubmit: clientSchema,
    // The API has the last word. A 422 maps its field messages onto the fields of the form.
    onSubmitAsync: async ({ value }) => {
      try {
        await apiClient.post(API_ROUTES.clients.list, value, z.unknown());
        return null;
      } catch (error) {
        if (!(error instanceof ApiError) || error.status !== 422) throw error;
        const { errors = {} } = error.body;
        return {
          form: 'Please check the highlighted fields and try again.',
          fields: Object.fromEntries(
            Object.entries(errors).map(([field, messages]) => [field, messages.join(' ')]),
          ),
        };
      }
    },
  },
});

const formError = form.useStore((state) => state.errorMap.onSubmit);
</script>

<template>
  <form novalidate class="flex flex-col gap-4" @submit.prevent.stop="form.handleSubmit()">
    <p v-if="typeof formError === 'string'" role="alert" class="text-danger">{{ formError }}</p>

    <form.Field name="name">
      <template #default="{ field }">
        <label for="client-name">Name</label>
        <input
          id="client-name"
          :value="field.state.value"
          autocomplete="off"
          @input="field.handleChange(($event.target as HTMLInputElement).value)"
          @blur="field.handleBlur"
        />
        <p v-for="error in field.state.meta.errors" :key="String(error)" role="alert">
          {{ typeof error === 'string' ? error : error?.message }}
        </p>
      </template>
    </form.Field>

    <form.Field name="email">
      <template #default="{ field }">
        <label for="client-email">Email</label>
        <input
          id="client-email"
          type="email"
          :value="field.state.value"
          autocomplete="off"
          @input="field.handleChange(($event.target as HTMLInputElement).value)"
          @blur="field.handleBlur"
        />
        <p v-for="error in field.state.meta.errors" :key="String(error)" role="alert">
          {{ typeof error === 'string' ? error : error?.message }}
        </p>
      </template>
    </form.Field>

    <AppButton type="submit">Save</AppButton>
  </form>
</template>
```

The example passes `pnpm typecheck` with the template's `strictTemplates`. `handleSubmit` is async, so a test waits for the messages with `vi.waitFor`. Set `autocomplete` to the field's purpose (`email`, `given-name`) on a form for the user's own details. A password stays in the form state and never goes into a store or the URL.

## The sample route

`/health` is the template's one sample route. `src/features/health/HealthPage.vue` reads `GET /api/health/status` through `useHealthQuery` and renders loading, error with a retry, and the result. The Pinia store `healthStore.ts` holds whether the details are open. `/` redirects to `/health`, and any other address shows `src/pages/NotFoundPage.vue`. A product replaces the redirect with its home page and keeps or removes the sample feature.

## The shell

`App.vue` renders the header and the only `<main>` of the app, so a page never renders another. Each page renders one `h1`, and while a page loads, the loading state sits under that `h1`. The router sets `document.title` from `meta.title` and the product name.

## Document head and crawlers

`src/config/product.json` holds the product name and pitch. `vite/siteHead.ts` fills the `<!--site-head-->` marker of `index.html` with the title, the description and the robots tag, escaping the text, and writes `robots.txt`. Only a build with `VITE_APP_ENVIRONMENT=production` lets crawlers in. Any other environment gets `noindex, nofollow` and `Disallow: /`.

## Styling

Tailwind 4 reads the tokens in the `@theme` block of `src/styles.css`. The default palette is removed, so a color class names a token (`bg-surface`, `text-body`, `border-subtle`) or does not exist. `src/styles.test.ts` computes the contrast of each text token on the surfaces it is used on. The stylesheet also holds the one focus style and the one reduced-motion rule. Tailwind scans `src/` only.

## Tests

Vitest runs `src/**/*.test.ts`, `test/**/*.test.ts` and `vite/**/*.test.ts` in jsdom. Component tests use Vue Test Utils, and the API is a stubbed `fetch`. `test/support/helpers.ts` builds a Pinia and a query client without retries. The Playwright tests in `e2e/` are not picked up by Vitest.

## Gates

The checks every change must pass are listed in `.factory/recipe.yml`. `.github/workflows/` runs the same checks on pull requests to `main`, and `static.yml` also runs `pnpm audit --prod --audit-level=high`. A newly published advisory can therefore fail a pull request that did not change the dependency.
