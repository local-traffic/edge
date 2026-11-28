<template>
  <div class="card flex flex-col gap-6">
    <h2 class="text-2xl font-bold">About</h2>

    <section class="bg-surface-card rounded p-4" data-testid="third-party-licences">
      <h3 class="text-lg font-semibold mb-2">Third-party software</h3>
      <p class="text-surface-500">Libraries used by this device and their licences.</p>
    </section>

    <section class="bg-surface-card rounded p-4">
      <h3 class="text-lg font-semibold mb-2">User interface</h3>
      <ul class="list-disc pl-6 flex flex-col gap-1">
        <li>
          Based on Sakai for PrimeVue:
          <a href="https://sakai.primevue.org" target="_blank" rel="noopener" class="text-primary">Sakai live</a>,
          <a href="https://github.com/primefaces/sakai-vue" target="_blank" rel="noopener" class="text-primary">Sakai on GitHub</a>
        </li>
        <li>
          <router-link to="/style-guide" class="text-primary">Style guide catalog</router-link> of the app's components
        </li>
      </ul>
    </section>
  </div>
</template>
