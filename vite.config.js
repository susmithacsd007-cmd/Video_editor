import tailwind from '@tailwindcss/vite'
export default {
  plugins: [tailwind()],
  server: {fs:{deny:['**/.env*','**/.git/**','**/.venv/**','**/data/**','**/test-results/**','**/*.sqlite*','**/media/**','**/*.{crt,pem}']},host:'127.0.0.1', strictPort:true, proxy:{'/api':process.env.SIMPLE_API || 'http://127.0.0.1:8000'}}
}
