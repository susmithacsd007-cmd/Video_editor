import {test,expect} from '@playwright/test'
import {execFileSync} from 'node:child_process'

test('import, reopen and play', async ({page}, info)=>{
  test.setTimeout(90000)
  const path=info.outputPath('sample.mp4')
  execFileSync('.venv/Scripts/python.exe',['-c',
    'import backend.main,sys,subprocess; subprocess.run(sys.argv[1:],check=True)',
    'ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc2=size=640x360:rate=25:duration=4',
    '-f','lavfi','-i','sine=duration=4','-c:v','libx264','-c:a','aac',path])
  await page.goto('/')
  await page.getByText('New project').click()
  const name='Reel '+Date.now()
  await page.getByPlaceholder('Untitled project').fill(name)
  await page.getByText('Create project').click()
  await expect(page.getByText('Import videos')).toBeVisible()
  await page.locator('input[type=file]').setInputFiles(path)
  await expect(page.getByText(/25.00 fps/)).toBeVisible({timeout:30000})
  await page.reload()
  await page.getByText(name).click()
  await expect(page.getByText(/25.00 fps/)).toBeVisible()
  await expect.poll(()=>page.locator('img').evaluate(el=>el.naturalWidth)).toBe(320)
  const player=page.locator('video')
  await player.evaluate(async v=>{v.muted=true;await v.play()})
  await expect.poll(()=>player.evaluate(v=>v.currentTime)).toBeGreaterThan(0.5)
  expect(await player.evaluate(v=>v.videoWidth)).toBe(640)
})
