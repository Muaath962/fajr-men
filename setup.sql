-- رجال الفجر: إنشاء الجداول والدوال في Supabase
-- الصق هذا الملف كاملًا في SQL Editor ثم اضغط Run

create extension if not exists pgcrypto with schema extensions;

-- ===== الجداول =====
create table if not exists mosques (
  id uuid primary key default gen_random_uuid(),
  name text not null
);
create table if not exists halaqat (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  mosque_id uuid not null references mosques(id) on delete cascade
);
create table if not exists students (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  halaqa_id uuid not null references halaqat(id) on delete cascade,
  seq bigint generated always as identity
);
create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  username text not null,
  pass_hash text not null,
  role text not null check (role in ('admin','supervisor','teacher')),
  mosque_id uuid references mosques(id) on delete cascade,
  halaqa_id uuid references halaqat(id) on delete cascade
);
create unique index if not exists users_username_key on users (lower(username));
create table if not exists sessions (
  token uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  created_at timestamptz not null default now()
);
create table if not exists attendance (
  halaqa_id uuid not null references halaqat(id) on delete cascade,
  day date not null,
  marks jsonb not null default '{}',
  primary key (halaqa_id, day)
);
create table if not exists login_fail (
  username text primary key,
  n int not null default 0,
  last_at timestamptz not null default now()
);

-- لا وصول مباشر للجداول: كل شيء عبر الدوال أدناه
alter table mosques enable row level security;
alter table halaqat enable row level security;
alter table students enable row level security;
alter table users enable row level security;
alter table sessions enable row level security;
alter table attendance enable row level security;
alter table login_fail enable row level security;
revoke all on all tables in schema public from anon, authenticated;

-- ===== دوال داخلية =====
create or replace function _auth(p_token uuid) returns users
language plpgsql security definer set search_path = public, extensions as $$
declare u users;
begin
  select us.* into u from sessions s join users us on us.id = s.user_id
   where s.token = p_token and s.created_at > now() - interval '60 days';
  if not found then raise exception 'bad_token'; end if;
  return u;
end $$;

create or replace function _can_halaqa(u users, h uuid) returns boolean
language sql stable security definer set search_path = public, extensions as $$
  select coalesce(case
    when u.role = 'admin' then exists (select 1 from halaqat where id = h)
    when u.role = 'supervisor' then exists (select 1 from halaqat where id = h and mosque_id = u.mosque_id)
    else u.halaqa_id = h and exists (select 1 from halaqat where id = h)
  end, false)
$$;

create or replace function _visible_halaqat(u users) returns setof uuid
language sql stable security definer set search_path = public, extensions as $$
  select h.id from halaqat h
   where u.role = 'admin'
      or (u.role = 'supervisor' and h.mosque_id = u.mosque_id)
      or (u.role = 'teacher' and h.id = u.halaqa_id)
$$;

-- ===== دوال التطبيق =====
create or replace function app_ping() returns text
language sql security definer set search_path = public as $$ select 'ok' $$;

create or replace function app_login(p_username text, p_password text) returns jsonb
language plpgsql security definer set search_path = public, extensions as $$
declare u users; f login_fail; t uuid; un text := lower(trim(coalesce(p_username, '')));
begin
  select * into f from login_fail where username = un;
  if found and f.n >= 8 and f.last_at > now() - interval '10 minutes' then
    return jsonb_build_object('error', 'locked');
  end if;
  select * into u from users where lower(username) = un;
  if not found or u.pass_hash <> crypt(coalesce(p_password, ''), u.pass_hash) then
    insert into login_fail(username, n, last_at) values (un, 1, now())
      on conflict (username) do update
        set n = case when login_fail.last_at < now() - interval '10 minutes' then 1 else login_fail.n + 1 end,
            last_at = now();
    return jsonb_build_object('error', 'bad_credentials');
  end if;
  delete from login_fail where username = un;
  delete from sessions where created_at < now() - interval '60 days';
  insert into sessions(user_id) values (u.id) returning token into t;
  return jsonb_build_object('token', t);
end $$;

create or replace function app_logout(p_token uuid) returns boolean
language sql security definer set search_path = public as $$
  delete from sessions where token = p_token; select true
$$;

create or replace function app_load(p_token uuid) returns jsonb
language plpgsql security definer set search_path = public, extensions as $$
declare u users; mid uuid;
begin
  u := _auth(p_token);
  mid := case when u.role = 'teacher' then (select mosque_id from halaqat where id = u.halaqa_id) else u.mosque_id end;
  return jsonb_build_object(
    'me', jsonb_build_object('id', u.id, 'name', u.name, 'role', u.role, 'mosque_id', mid, 'halaqa_id', u.halaqa_id),
    'mosques', coalesce((select jsonb_agg(jsonb_build_object('id', m.id, 'name', m.name))
        from mosques m where u.role = 'admin' or m.id = mid), '[]'::jsonb),
    'halaqat', coalesce((select jsonb_agg(jsonb_build_object('id', h.id, 'name', h.name, 'mosque_id', h.mosque_id))
        from halaqat h where h.id in (select _visible_halaqat(u))), '[]'::jsonb),
    'students', coalesce((select jsonb_agg(jsonb_build_object('id', s.id, 'name', s.name, 'halaqa_id', s.halaqa_id) order by s.seq)
        from students s where s.halaqa_id in (select _visible_halaqat(u))), '[]'::jsonb),
    'users', coalesce((select jsonb_agg(jsonb_build_object('id', x.id, 'name', x.name, 'username', x.username,
          'role', x.role, 'mosque_id', x.mosque_id, 'halaqa_id', x.halaqa_id))
        from users x
        where u.role <> 'teacher' and x.role <> 'admin'
          and (u.role = 'admin' or (x.role = 'teacher' and x.halaqa_id in (select _visible_halaqat(u))))), '[]'::jsonb),
    'attendance', coalesce((select jsonb_agg(jsonb_build_object('halaqa_id', a.halaqa_id, 'day', a.day, 'marks', a.marks))
        from attendance a where a.halaqa_id in (select _visible_halaqat(u))), '[]'::jsonb)
  );
end $$;

create or replace function app_save_mosque(p_token uuid, p_id uuid, p_name text) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users;
begin
  u := _auth(p_token);
  if u.role <> 'admin' then raise exception 'forbidden'; end if;
  if coalesce(trim(p_name), '') = '' then raise exception 'bad_input'; end if;
  if p_id is null then insert into mosques(name) values (trim(p_name));
  else
    update mosques set name = trim(p_name) where id = p_id;
    if not found then raise exception 'not_found'; end if;
  end if;
  return true;
end $$;

create or replace function app_save_halaqa(p_token uuid, p_id uuid, p_name text, p_mosque_id uuid) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; mid uuid;
begin
  u := _auth(p_token);
  if u.role = 'teacher' then raise exception 'forbidden'; end if;
  if coalesce(trim(p_name), '') = '' then raise exception 'bad_input'; end if;
  mid := case when u.role = 'supervisor' then u.mosque_id else p_mosque_id end;
  if not exists (select 1 from mosques where id = mid) then raise exception 'bad_input'; end if;
  if p_id is null then
    insert into halaqat(name, mosque_id) values (trim(p_name), mid);
  else
    if not _can_halaqa(u, p_id) then raise exception 'forbidden'; end if;
    update halaqat set name = trim(p_name), mosque_id = mid where id = p_id;
  end if;
  return true;
end $$;

create or replace function app_save_user(p_token uuid, p_id uuid, p_name text, p_username text, p_password text,
                                         p_role text, p_mosque_id uuid, p_halaqa_id uuid) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; t users;
begin
  u := _auth(p_token);
  if u.role = 'teacher' then raise exception 'forbidden'; end if;
  if p_role not in ('supervisor', 'teacher') or coalesce(trim(p_name), '') = ''
     or coalesce(trim(p_username), '') = '' or p_username ~ '\s' then raise exception 'bad_input'; end if;
  if u.role = 'supervisor' and p_role <> 'teacher' then raise exception 'forbidden'; end if;
  if p_role = 'teacher' then
    if not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  elsif not exists (select 1 from mosques where id = p_mosque_id) then raise exception 'bad_input';
  end if;
  if p_id is null then
    if coalesce(length(p_password), 0) < 4 then raise exception 'bad_input'; end if;
    insert into users(name, username, pass_hash, role, mosque_id, halaqa_id)
    values (trim(p_name), trim(p_username), crypt(p_password, gen_salt('bf')), p_role,
            case when p_role = 'supervisor' then p_mosque_id end,
            case when p_role = 'teacher' then p_halaqa_id end);
  else
    select * into t from users where id = p_id;
    if not found or t.role = 'admin' then raise exception 'not_found'; end if;
    if u.role = 'supervisor' and (t.role <> 'teacher' or not _can_halaqa(u, t.halaqa_id)) then
      raise exception 'forbidden';
    end if;
    if coalesce(p_password, '') <> '' and length(p_password) < 4 then raise exception 'bad_input'; end if;
    update users set name = trim(p_name), username = trim(p_username),
           pass_hash = case when coalesce(p_password, '') <> '' then crypt(p_password, gen_salt('bf')) else pass_hash end,
           role = p_role,
           mosque_id = case when p_role = 'supervisor' then p_mosque_id end,
           halaqa_id = case when p_role = 'teacher' then p_halaqa_id end
     where id = p_id;
  end if;
  return true;
exception when unique_violation then
  raise exception 'username_taken';
end $$;

create or replace function app_add_students(p_token uuid, p_halaqa_id uuid, p_names text[]) returns integer
language plpgsql security definer set search_path = public, extensions as $$
declare u users; n int;
begin
  u := _auth(p_token);
  if not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  insert into students(name, halaqa_id)
    select left(trim(x), 120), p_halaqa_id from unnest(p_names) with ordinality as n(x, i) where trim(x) <> '' order by i limit 300;
  get diagnostics n = row_count;
  return n;
end $$;

create or replace function app_save_student(p_token uuid, p_id uuid, p_name text) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; s students;
begin
  u := _auth(p_token);
  select * into s from students where id = p_id;
  if not found then raise exception 'not_found'; end if;
  if not _can_halaqa(u, s.halaqa_id) then raise exception 'forbidden'; end if;
  if coalesce(trim(p_name), '') = '' then raise exception 'bad_input'; end if;
  update students set name = left(trim(p_name), 120) where id = p_id;
  return true;
end $$;

create or replace function app_delete(p_token uuid, p_kind text, p_id uuid) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; s students; t users;
begin
  u := _auth(p_token);
  if p_kind = 'mosque' then
    if u.role <> 'admin' then raise exception 'forbidden'; end if;
    delete from mosques where id = p_id;
  elsif p_kind = 'halaqa' then
    if u.role = 'teacher' or not _can_halaqa(u, p_id) then raise exception 'forbidden'; end if;
    delete from halaqat where id = p_id;
  elsif p_kind = 'student' then
    select * into s from students where id = p_id;
    if not found then return true; end if;
    if not _can_halaqa(u, s.halaqa_id) then raise exception 'forbidden'; end if;
    delete from students where id = p_id;
  elsif p_kind = 'user' then
    select * into t from users where id = p_id;
    if not found then return true; end if;
    if t.role = 'admin' or t.id = u.id or u.role = 'teacher' then raise exception 'forbidden'; end if;
    if u.role = 'supervisor' and (t.role <> 'teacher' or not _can_halaqa(u, t.halaqa_id)) then
      raise exception 'forbidden';
    end if;
    delete from users where id = p_id;
  else
    raise exception 'bad_input';
  end if;
  return true;
end $$;

create or replace function app_mark(p_token uuid, p_halaqa_id uuid, p_day date, p_student_id uuid, p_value text) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users;
begin
  u := _auth(p_token);
  if not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  if p_value is not null and p_value not in ('p', 'a', 'e') then raise exception 'bad_input'; end if;
  if not exists (select 1 from students where id = p_student_id and halaqa_id = p_halaqa_id) then
    raise exception 'bad_input';
  end if;
  insert into attendance(halaqa_id, day, marks)
  values (p_halaqa_id, p_day,
          case when p_value is null then '{}'::jsonb else jsonb_build_object(p_student_id::text, p_value) end)
  on conflict (halaqa_id, day) do update
    set marks = case when p_value is null then attendance.marks - (p_student_id::text)
                     else attendance.marks || jsonb_build_object(p_student_id::text, p_value) end;
  delete from attendance where halaqa_id = p_halaqa_id and day = p_day and marks = '{}'::jsonb;
  return true;
end $$;

create or replace function app_mark_all(p_token uuid, p_halaqa_id uuid, p_day date) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; allp jsonb;
begin
  u := _auth(p_token);
  if not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  select coalesce(jsonb_object_agg(id::text, 'p'::text), '{}'::jsonb) into allp from students where halaqa_id = p_halaqa_id;
  if allp = '{}'::jsonb then return true; end if;
  insert into attendance(halaqa_id, day, marks) values (p_halaqa_id, p_day, allp)
  on conflict (halaqa_id, day) do update set marks = allp || attendance.marks;
  return true;
end $$;

create or replace function app_change_password(p_token uuid, p_old text, p_new text) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users;
begin
  u := _auth(p_token);
  if u.pass_hash <> crypt(coalesce(p_old, ''), u.pass_hash) then raise exception 'bad_credentials'; end if;
  if coalesce(length(p_new), 0) < 4 then raise exception 'bad_input'; end if;
  update users set pass_hash = crypt(p_new, gen_salt('bf')) where id = u.id;
  return true;
end $$;

-- ===== الصلاحيات: الدوال العامة فقط =====
revoke all on all functions in schema public from public, anon, authenticated;
grant execute on function
  app_ping(), app_login(text, text), app_logout(uuid), app_load(uuid),
  app_save_mosque(uuid, uuid, text), app_save_halaqa(uuid, uuid, text, uuid),
  app_save_user(uuid, uuid, text, text, text, text, uuid, uuid),
  app_add_students(uuid, uuid, text[]), app_save_student(uuid, uuid, text),
  app_delete(uuid, text, uuid), app_mark(uuid, uuid, date, uuid, text),
  app_mark_all(uuid, uuid, date), app_change_password(uuid, text, text)
to anon, authenticated;
