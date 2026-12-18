// npm run build 결과(dist/)를 백엔드 저장소의 app/web/ 에 그대로 복사한다. (v5.3 V12)
import { cpSync, existsSync, rmSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const dist = resolve(here, '..', 'dist')
const target = resolve(here, '..', '..', 'app', 'web')
if (!existsSync(resolve(dist, 'index.html'))) {
  console.error('dist/index.html 이 없습니다. 먼저 npm run build 를 실행하세요.')
  process.exit(1)
}
rmSync(target, { recursive: true, force: true })
cpSync(dist, target, { recursive: true })
console.log('복사 완료:', target)
