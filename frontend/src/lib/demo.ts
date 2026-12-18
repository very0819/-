// 간편 로그인(시연용, v5.3 V11). 공개 시연 비밀번호는 이 파일 한 곳에만 둔다.
export const DEMO_PASSWORD = 'Demo1234'

export interface DemoAccount {
  login_id: string
  label: string
}

export const DEMO_BENEFICIARIES: DemoAccount[] = [
  { login_id: 'user_a', label: '수혜자 A · 김*철' },
  { login_id: 'user_b', label: '수혜자 B · 박*순' },
  { login_id: 'user_c', label: '수혜자 C · 이*준' },
  { login_id: 'user_d', label: '수혜자 D · 최*호' },
]

export const DEMO_ADMIN: DemoAccount = { login_id: 'admin_junggu', label: '복지 담당자로 시작' }
