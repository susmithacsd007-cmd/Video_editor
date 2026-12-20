import tailwind from '@tailwindcss/vite'
export default {
  plugins: [tailwind()],
  server: {host:'127.0.0.1', strictPort:true, proxy:{'/api':'http://127.0.0.1:8000'}}
}
