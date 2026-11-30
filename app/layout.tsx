import type { ReactNode } from 'react';

export const metadata = { title: '혼밥 밥친구 광고 에이전트' };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko">
      <body style={{ margin: 0, fontFamily: 'system-ui, -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif', background: '#f7f5f2', color: '#222' }}>
        {children}
      </body>
    </html>
  );
}
