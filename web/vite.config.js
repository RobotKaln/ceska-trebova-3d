import { defineConfig } from 'vite'
// relative addresses: the same build runs at a domain of its own and in a folder of GitHub Pages
export default defineConfig({ base: './', build: { outDir: '../dist', emptyOutDir: true, chunkSizeWarningLimit: 900 } })
