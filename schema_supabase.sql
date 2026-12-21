-- 코스(Koseu) 실사용 베타 스키마 (Supabase / PostgreSQL)
-- 베타는 무료, 실제 보증금·결제 없음. 정식 출시 전 PG·약관·신고 검토 필요.
create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  nickname text not null check (char_length(nickname) between 2 and 20),
  age int not null check (age >= 19 and age <= 80),
  gender text not null check (gender in ('여성','남성','기타')),
  region text not null,
  intro text not null default '',
  interests text[] not null default '{}',
  course_type text not null default '가볍게' check (course_type in ('가볍게','체험')),
  photo_url text,
  manner_temp numeric(4,1) not null default 36.5,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.invites (
  id uuid primary key default gen_random_uuid(),
  sender_id uuid not null references public.profiles(id) on delete cascade,
  receiver_id uuid not null references public.profiles(id) on delete cascade,
  course_type text not null check (course_type in ('가볍게','체험')),
  title text not null,
  course jsonb not null default '[]'::jsonb,
  meet_at timestamptz,
  message text not null default '',
  status text not null default 'pending' check (status in ('pending','accepted','declined','completed','cancelled')),
  created_at timestamptz not null default now(),
  responded_at timestamptz,
  check (sender_id <> receiver_id)
);
create unique index if not exists invites_one_pending
  on public.invites(sender_id, receiver_id) where status = 'pending';

create table if not exists public.messages (
  id uuid primary key default gen_random_uuid(),
  invite_id uuid not null references public.invites(id) on delete cascade,
  sender_id uuid not null references public.profiles(id) on delete cascade,
  body text not null check (char_length(body) between 1 and 1000),
  created_at timestamptz not null default now()
);

create table if not exists public.reports (
  id uuid primary key default gen_random_uuid(),
  reporter_id uuid not null references public.profiles(id) on delete cascade,
  reported_id uuid not null references public.profiles(id) on delete cascade,
  reason text not null,
  created_at timestamptz not null default now()
);

create table if not exists public.blocks (
  blocker_id uuid not null references public.profiles(id) on delete cascade,
  blocked_id uuid not null references public.profiles(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (blocker_id, blocked_id)
);

-- 하루 초대 2회 제한 (베타 무료)
create or replace function public.check_invite_limit() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if (select count(*) from public.invites
      where sender_id = new.sender_id
        and created_at >= date_trunc('day', now() at time zone 'Asia/Seoul') at time zone 'Asia/Seoul') >= 2 then
    raise exception '하루 초대 2회를 모두 썼어요. 내일 다시 보내주세요.';
  end if;
  return new;
end $$;
drop trigger if exists trg_invite_limit on public.invites;
create trigger trg_invite_limit before insert on public.invites
  for each row execute function public.check_invite_limit();

-- 만남 완료: 양쪽 매너온도 +0.1
create or replace function public.complete_invite(p_invite uuid) returns void
language plpgsql security definer set search_path = public as $$
declare v record;
begin
  select * into v from public.invites where id = p_invite;
  if v is null then raise exception '초대장을 찾을 수 없어요.'; end if;
  if auth.uid() not in (v.sender_id, v.receiver_id) then raise exception '권한이 없어요.'; end if;
  if v.status <> 'accepted' then raise exception '수락된 초대만 완료할 수 있어요.'; end if;
  update public.invites set status='completed', responded_at=now() where id=p_invite;
  update public.profiles set manner_temp = least(manner_temp + 0.1, 99.9)
   where id in (v.sender_id, v.receiver_id);
end $$;

alter table public.profiles enable row level security;
alter table public.invites enable row level security;
alter table public.messages enable row level security;
alter table public.reports enable row level security;
alter table public.blocks enable row level security;

drop policy if exists profiles_select on public.profiles;
create policy profiles_select on public.profiles for select to authenticated using (is_active or id = auth.uid());
drop policy if exists profiles_insert on public.profiles;
create policy profiles_insert on public.profiles for insert to authenticated with check (id = auth.uid());
drop policy if exists profiles_update on public.profiles;
create policy profiles_update on public.profiles for update to authenticated using (id = auth.uid()) with check (id = auth.uid());

drop policy if exists invites_select on public.invites;
create policy invites_select on public.invites for select to authenticated
  using (auth.uid() in (sender_id, receiver_id));
drop policy if exists invites_insert on public.invites;
create policy invites_insert on public.invites for insert to authenticated
  with check (sender_id = auth.uid());
drop policy if exists invites_update on public.invites;
create policy invites_update on public.invites for update to authenticated
  using (auth.uid() in (sender_id, receiver_id))
  with check (auth.uid() in (sender_id, receiver_id));

drop policy if exists messages_select on public.messages;
create policy messages_select on public.messages for select to authenticated using (
  exists (select 1 from public.invites i where i.id = invite_id
          and auth.uid() in (i.sender_id, i.receiver_id)
          and i.status in ('accepted','completed')));
drop policy if exists messages_insert on public.messages;
create policy messages_insert on public.messages for insert to authenticated with check (
  sender_id = auth.uid() and exists (
    select 1 from public.invites i where i.id = invite_id
     and auth.uid() in (i.sender_id, i.receiver_id)
     and i.status in ('accepted','completed')));

drop policy if exists reports_insert on public.reports;
create policy reports_insert on public.reports for insert to authenticated with check (reporter_id = auth.uid());
drop policy if exists blocks_all on public.blocks;
create policy blocks_all on public.blocks for all to authenticated
  using (blocker_id = auth.uid()) with check (blocker_id = auth.uid());

-- 실시간 채팅/초대 알림용
alter publication supabase_realtime add table public.messages;
alter publication supabase_realtime add table public.invites;
