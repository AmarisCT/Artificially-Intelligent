-- Artificially Intelligent: reader accounts, newsletter consent, saved reading, notes.
-- Run once in Supabase: SQL Editor -> New query -> paste -> Run.
-- Every table has row-level security: a signed-in reader can only ever see or change their own rows.

-- 1. Profile (newsletter consent). Created automatically when someone signs up.
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  newsletter boolean not null default false,
  created_at timestamptz not null default now()
);
alter table public.profiles enable row level security;
create policy "read own profile" on public.profiles for select using (auth.uid() = id);
create policy "update own profile" on public.profiles for update using (auth.uid() = id) with check (auth.uid() = id);

create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, newsletter)
  values (new.id, coalesce(new.raw_user_meta_data ->> 'newsletter', '') = 'true');
  return new;
end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- 2. Reading Desk (saved items), one row per reader.
create table if not exists public.desk (
  user_id uuid primary key references auth.users(id) on delete cascade,
  data jsonb not null default '{}'::jsonb check (pg_column_size(data) < 200000),
  updated_at timestamptz not null default now()
);
alter table public.desk enable row level security;
create policy "own desk" on public.desk for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- 3. Notes on essay paragraphs.
create table if not exists public.annotations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  slug text not null check (char_length(slug) <= 200),
  para integer not null check (para >= 0),
  quote text not null default '' check (char_length(quote) <= 300),
  body text not null check (char_length(body) between 1 and 2000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists annotations_user_slug on public.annotations (user_id, slug);
alter table public.annotations enable row level security;
create policy "own notes" on public.annotations for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- 4. Let a reader delete their own account and everything attached to it.
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = public, auth as $$
begin
  delete from auth.users where id = auth.uid();
end $$;
revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;

-- 5. Table permissions: signed-in readers only (visitors who are not signed in get no access).
grant select, update on public.profiles to authenticated;
grant select, insert, update, delete on public.desk to authenticated;
grant select, insert, update, delete on public.annotations to authenticated;

-- Newsletter list (confirmed emails that opted in). Run this whenever you want to export it:
--   select u.email from public.profiles p join auth.users u on u.id = p.id
--   where p.newsletter and u.email_confirmed_at is not null;
