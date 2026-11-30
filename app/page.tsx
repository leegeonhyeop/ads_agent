import Link from 'next/link';

export default function Home() {
  return (
    <main style={{ maxWidth: 480, margin: '48px auto', padding: 16 }}>
      <h1 style={{ fontSize: 22 }}>혼밥 밥친구 광고 에이전트</h1>
      <ul style={{ lineHeight: 2 }}>
        <li><Link href="/admin/ads">관리자: 광고 만들기</Link></li>
        <li><Link href="/map-demo">데모: 가게 리스트에 광고 끼우기</Link></li>
      </ul>
    </main>
  );
}
