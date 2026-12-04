<script setup lang="ts">
import DefaultTheme from 'vitepress/theme-without-fonts'
import FontSizeSwitch from './FontSizeSwitch.vue'

const { Layout } = DefaultTheme
</script>

<template>
  <Layout>
    <template #nav-bar-content-after>
      <FontSizeSwitch />
    </template>
    <template #nav-screen-content-after>
      <FontSizeSwitch screen />
    </template>
  </Layout>
</template>
