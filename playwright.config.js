import {defineConfig} from '@playwright/test'
export default defineConfig({
  use:{channel:'chrome',baseURL:'http://127.0.0.1:5194'},
  webServer:[
    {timeout:180000,command:(process.env.SIMPLE_PYTHON||'.venv\\Scripts\\python.exe')+' -m uvicorn backend.main:app --port 8194',
     env:{SIMPLE_DATA:'data/browser-tests'},port:8194},
    {timeout:180000,command:'node node_modules/vite/bin/vite.js --port 5194',env:{SIMPLE_API:'http://127.0.0.1:8194'},port:5194}
  ]
})
