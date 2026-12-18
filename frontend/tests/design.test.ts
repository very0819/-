// F25 디자인 토큰(06_DESIGN.md §11)과 소스 검색(F14, F19, F23). 소스 파일을 읽어서 확인한다.
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

const ROOT = join(process.cwd(), '/')
const SRC = join(ROOT, 'src')

function walk(dir: string): string[] {
  const files: string[] = []
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) files.push(...walk(full))
    else files.push(full)
  }
  return files
}

const all = walk(SRC)
const cssFiles = all.filter((file) => file.endsWith('.css'))
const tsFiles = all.filter((file) => file.endsWith('.ts'))
const textFiles = [...cssFiles, ...tsFiles, join(ROOT, 'index.html')]
const read = (file: string) => readFileSync(file, 'utf8')
const rel = (file: string) => file.slice(ROOT.length)
const tokens = read(join(SRC, 'styles', 'tokens.css'))

function hits(files: string[], pattern: RegExp): string[] {
  const found: string[] = []
  for (const file of files) {
    if (pattern.test(read(file))) found.push(rel(file))
  }
  return found
}

function declared(name: string): string {
  const root = tokens.slice(tokens.indexOf(':root'), tokens.indexOf('}'))
  const match = new RegExp(`${name}:\\s*([^;]+);`).exec(root)
  if (!match) throw new Error(`토큰 없음: ${name}`)
  return match[1].trim()
}

describe('F25 디자인 토큰', () => {
  it('tokens.css 밖의 .css·.ts에 # 색 값이 없다', () => {
    const others = textFiles.filter((file) => !file.endsWith('tokens.css'))
    expect(hits(others, /#[0-9A-Fa-f]{3,8}\b/)).toEqual([])
  })

  it('팔레트 8개와 위험 단계 색이 표와 같다', () => {
    const expected: Record<string, string> = {
      '--c-mosi': '#EDF1EE',
      '--c-baekja': '#FBFCFA',
      '--c-meok': '#1D2A24',
      '--c-meok-soft': '#4B5A52',
      '--c-jjok': '#244A7C',
      '--c-jjok-pale': '#DCE5F0',
      '--c-dancheong': '#B8361C',
      '--c-line': '#C5D0C9',
      '--risk-high-bg': '#B8361C',
      '--risk-high-fg': '#FFFFFF',
      '--risk-medium-bg': '#F6E7C4',
      '--risk-medium-fg': '#6E4600',
      '--risk-low-bg': '#E1EEE6',
      '--risk-low-fg': '#2E6B4F',
      '--risk-unknown-bg': '#FBFCFA',
      '--risk-unknown-fg': '#4B5A52',
      '--risk-unknown-border': '#8A958F',
    }
    for (const [name, value] of Object.entries(expected)) expect(declared(name).toUpperCase()).toBe(value)
  })

  it('그라데이션·흐림 효과가 없다', () => {
    expect(hits(cssFiles, /(linear|radial|conic)-gradient|backdrop-filter/)).toEqual([])
  })

  it('box-shadow는 시트·패널 클래스 한 곳에만 있다', () => {
    const found = cssFiles.flatMap((file) => {
      const text = read(file)
      return Array.from(text.matchAll(/box-shadow/g)).map(() => rel(file))
    })
    expect(found).toHaveLength(1)
    const base = read(join(SRC, 'styles', 'base.css'))
    expect(/\.sheet,\s*\.side-panel\s*\{[^}]*box-shadow/.test(base)).toBe(true)
  })

  it('font-family 첫 글꼴이 나눔스퀘어 네오 또는 고운바탕뿐이고 다른 글꼴 이름이 없다', () => {
    const fontVars: Record<string, string> = {
      'var(--font-body)': declared('--font-body'),
      'var(--font-serif)': declared('--font-serif'),
    }
    for (const file of cssFiles) {
      for (const match of read(file).matchAll(/font-family:\s*([^;]+);/g)) {
        const value = fontVars[match[1].trim()] ?? match[1].trim()
        expect(value.startsWith('"NanumSquare Neo"') || value.startsWith('"Gowun Batang"'), `${rel(file)}: ${value}`).toBe(true)
      }
    }
    expect(hits(textFiles, /Pretendard|Noto Sans KR|Roboto|["']Inter["']|\bInter,/)).toEqual([])
  })

  it('text-transform: uppercase가 없다', () => {
    expect(hits(cssFiles, /text-transform:\s*uppercase/)).toEqual([])
  })

  it('차트 라이브러리와 <canvas>가 없다 (F23)', () => {
    expect(hits(textFiles, /chart\.js|recharts|echarts|\bd3\b|<canvas|polyline/i)).toEqual([])
    const pkg = read(join(ROOT, 'package.json'))
    expect(pkg).not.toMatch(/chart\.js|recharts|echarts|"d3/i)
  })

  it('화면 소스에 이모지가 없다', () => {
    expect(hits([...tsFiles, join(ROOT, 'index.html')], /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u)).toEqual([])
  })

  it('수혜자 크기: --fs-body 18px 이상, --fs-small 16px 이상, --tap-min 56px 이상, .btn이 min-height: var(--tap-min)', () => {
    expect(parseInt(declared('--fs-body'), 10)).toBeGreaterThanOrEqual(18)
    expect(parseInt(declared('--fs-small'), 10)).toBeGreaterThanOrEqual(16)
    expect(parseInt(declared('--tap-min'), 10)).toBeGreaterThanOrEqual(56)
    const base = read(join(SRC, 'styles', 'base.css'))
    expect(/\.btn\s*\{[^}]*min-height:\s*var\(--tap-min\)/.test(base)).toBe(true)
  })

  it('글꼴 파일(woff2)이 src/assets/fonts에 있고 외부 글꼴 주소가 없다', () => {
    const fonts = readdirSync(join(SRC, 'assets', 'fonts'))
    expect(fonts.some((name) => /NanumSquareNeo.*\.woff2$/.test(name))).toBe(true)
    expect(fonts.some((name) => /GowunBatang.*\.woff2$/.test(name))).toBe(true)
    expect(hits(cssFiles, /url\(\s*["']?https?:/)).toEqual([])
    expect(existsSync(join(SRC, 'assets', 'icons', 'bowl-full.svg'))).toBe(true)
  })
})

describe('소스 검색', () => {
  it('F14 risk_score, risk_level, predicted_d_day가 0건', () => {
    expect(hits(tsFiles, /\brisk_score\b|\brisk_level\b|\bpredicted_d_day\b/)).toEqual([])
  })

  it('F19 뺀 기능의 글자가 소스에 없다', () => {
    expect(hits(tsFiles, /시연 초기화|한파|현장 방문|오탐|식사기록|알레르기|못 먹는 음식/)).toEqual([])
  })

  it('F24 수혜자 화면 소스는 위험 지수 칸을 읽지 않는다', () => {
    const appFiles = tsFiles.filter((file) => file.includes(`${join('src', 'app')}`))
    expect(appFiles.length).toBeGreaterThan(3)
    expect(hits(appFiles, /risk_band|projected_risk|today_risk|baseline_risk/)).toEqual([])
  })

  it('저장소(localStorage)에 실명·전화·주소를 두지 않는다', () => {
    const text = tsFiles.map(read).join('\n')
    expect(/localStorage\.setItem\([^)]*(full_name|phone|detail_address|medical_note)/.test(text)).toBe(false)
  })

  it('비밀번호 Demo1234는 간편 로그인 파일 한 곳에만 있다', () => {
    expect(hits(tsFiles, /Demo1234/).map((file) => file.replace(/\\/g, '/'))).toEqual(['src/lib/demo.ts'])
  })
})
