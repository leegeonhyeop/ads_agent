-- 광고 카드 구역 (팀 Supabase honbap-dongseongro). SQL Editor에서 한 번 실행.
-- 팀 약속: 자기 구역(ads)에만 표를 만들고, 가게는 restaurant_id로 honbap.restaurants에 잇는다.
-- 앱(anon 키)에는 권한을 주지 않는다. 광고는 서버 함수(api/ads.py)가 service_role 키로만 읽고 쓴다.

create schema if not exists ads;

create table if not exists ads.ad_cards (
  id            text primary key,
  restaurant_id text references honbap.restaurants (restaurant_id) on delete cascade,  -- DB에 없는 가게(구글로 만든 광고)는 비어 있음
  status        text not null check (status in ('draft', 'published')),
  data          jsonb not null,
  created_at    timestamptz not null,
  updated_at    timestamptz not null
);
create index if not exists ad_cards_status on ads.ad_cards (status);

comment on table  ads.ad_cards is '광고 카드 (관리자가 만들고 게시한 것만 지도 가게 목록에 보임)';
comment on column ads.ad_cards.restaurant_id is '팀 혼밥 DB 식당ID. 폐업으로 가게가 빠지면 광고도 같이 지워짐';
comment on column ads.ad_cards.status is 'draft=초안, published=게시 중';
comment on column ads.ad_cards.data is '카드 전체(이름·문구·사진 이름·좌표·앱 번호 등)';

grant usage on schema ads to service_role;
grant all on all tables in schema ads to service_role;
alter table ads.ad_cards enable row level security;   -- anon/authenticated는 정책이 없으니 못 읽음

-- 마지막으로: Project Settings > Data API > Exposed schemas 에 ads 를 더한다 (주인 계정).
