-- تحديث 2: الشعلات + صفحة ولي الأمر + حذف بلا فقد للبيانات + صلاحيات الطلاب
-- الصق هذا الملف كاملًا في SQL Editor ثم Run (آمن إذا شغّلته أكثر من مرة)

-- ===== ١) تعديل الجداول =====
-- ترتيب الطلاب (من التحديث السابق)
alter table students add column if not exists seq bigint generated always as identity;

-- الحلقة والمسجد يصيران اختياريين: عند حذفهما يبقى ما يتبعهما
alter table halaqat alter column mosque_id drop not null;
alter table halaqat drop constraint if exists halaqat_mosque_id_fkey;
alter table halaqat add constraint halaqat_mosque_id_fkey
  foreign key (mosque_id) references mosques(id) on delete set null;

alter table students add column if not exists mosque_id uuid;
alter table students add column if not exists parent_phone text;
alter table students add column if not exists flame_from date;
alter table students alter column halaqa_id drop not null;
alter table students drop constraint if exists students_halaqa_id_fkey;
alter table students add constraint students_halaqa_id_fkey
  foreign key (halaqa_id) references halaqat(id) on delete set null;
alter table students drop constraint if exists students_mosque_id_fkey;
alter table students add constraint students_mosque_id_fkey
  foreign key (mosque_id) references mosques(id) on delete set null;
update students s set mosque_id = (select h.mosque_id from halaqat h where h.id = s.halaqa_id)
 where s.mosque_id is null and s.halaqa_id is not null;
alter table students add column if not exists parent_key text
  generated always as (right(regexp_replace(coalesce(parent_phone, ''), '\D', '', 'g'), 8)) stored;
create index if not exists students_parent_key_idx on students (parent_key);

alter table users drop constraint if exists users_mosque_id_fkey;
alter table users add constraint users_mosque_id_fkey
  foreign key (mosque_id) references mosques(id) on delete set null;
alter table users drop constraint if exists users_halaqa_id_fkey;
alter table users add constraint users_halaqa_id_fkey
  foreign key (halaqa_id) references halaqat(id) on delete set null;
update users u set mosque_id = (select h.mosque_id from halaqat h where h.id = u.halaqa_id)
 where u.role = 'teacher' and u.mosque_id is null and u.halaqa_id is not null;

-- سجل الحضور يبقى حتى لو حُذفت الحلقة
do $$ begin
  if not exists (select 1 from information_schema.columns
                  where table_schema = 'public' and table_name = 'attendance' and column_name = 'id') then
    alter table attendance drop constraint attendance_pkey;
    alter table attendance add column id uuid not null default gen_random_uuid();
    alter table attendance add primary key (id);
  end if;
end $$;
alter table attendance alter column halaqa_id drop not null;
alter table attendance drop constraint if exists attendance_halaqa_id_fkey;
alter table attendance add constraint attendance_halaqa_id_fkey
  foreign key (halaqa_id) references halaqat(id) on delete set null;
alter table attendance drop constraint if exists attendance_halaqa_day_key;
alter table attendance add constraint attendance_halaqa_day_key unique (halaqa_id, day);

create table if not exists parent_fail (
  ip_key text primary key,
  n int not null default 0,
  last_at timestamptz not null default now()
);
alter table parent_fail enable row level security;
revoke all on all tables in schema public from anon, authenticated;

-- ===== ٢) دوال داخلية =====
create or replace function _student_visible(u users, s students) returns boolean
language sql stable security definer set search_path = public, extensions as $$
  select case
    when u.role = 'admin' then true
    when u.role = 'supervisor' then u.mosque_id is not null and s.mosque_id = u.mosque_id
    else u.halaqa_id is not null and s.halaqa_id = u.halaqa_id
  end
$$;

-- ===== ٣) تحميل البيانات =====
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
        from halaqat h where u.role = 'admin'
          or (u.role = 'supervisor' and h.mosque_id is not null and h.mosque_id = u.mosque_id)
          or (u.role = 'teacher' and h.id = u.halaqa_id)), '[]'::jsonb),
    'students', coalesce((select jsonb_agg(jsonb_build_object('id', s.id, 'name', s.name, 'halaqa_id', s.halaqa_id,
          'mosque_id', s.mosque_id, 'phone', s.parent_phone, 'flame_from', s.flame_from) order by s.seq)
        from students s where _student_visible(u, s)), '[]'::jsonb),
    'users', coalesce((select jsonb_agg(jsonb_build_object('id', x.id, 'name', x.name, 'username', x.username,
          'role', x.role, 'mosque_id', x.mosque_id, 'halaqa_id', x.halaqa_id))
        from users x
        where u.role <> 'teacher' and x.role <> 'admin'
          and (u.role = 'admin' or (x.role = 'teacher' and x.mosque_id is not null and x.mosque_id = u.mosque_id))), '[]'::jsonb),
    'attendance', coalesce((select jsonb_agg(jsonb_build_object('halaqa_id', a.halaqa_id, 'day', a.day, 'marks', a.marks))
        from attendance a where a.halaqa_id in (
          select h.id from halaqat h where u.role = 'admin'
            or (u.role = 'supervisor' and h.mosque_id is not null and h.mosque_id = u.mosque_id)
            or (u.role = 'teacher' and h.id = u.halaqa_id))), '[]'::jsonb),
    'history', coalesce((select jsonb_object_agg(q.sid, q.arr) from (
          select s.id::text as sid,
                 jsonb_agg(jsonb_build_array(a.day, a.marks ->> (s.id::text)) order by a.day) as arr
            from students s join attendance a on (a.marks ->> (s.id::text)) is not null
           where _student_visible(u, s)
           group by s.id) q), '{}'::jsonb)
  );
end $$;

-- ===== ٤) الحلقات والمستخدمون =====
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
    update students set mosque_id = mid where halaqa_id = p_id;
    update users set mosque_id = mid where role = 'teacher' and halaqa_id = p_id;
  end if;
  return true;
end $$;

create or replace function app_save_user(p_token uuid, p_id uuid, p_name text, p_username text, p_password text,
                                         p_role text, p_mosque_id uuid, p_halaqa_id uuid) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; t users; hm uuid;
begin
  u := _auth(p_token);
  if u.role = 'teacher' then raise exception 'forbidden'; end if;
  if p_role not in ('supervisor', 'teacher') or coalesce(trim(p_name), '') = ''
     or coalesce(trim(p_username), '') = '' or p_username ~ '\s' then raise exception 'bad_input'; end if;
  if u.role = 'supervisor' and p_role <> 'teacher' then raise exception 'forbidden'; end if;
  if p_role = 'teacher' then
    if p_halaqa_id is null or not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
    select mosque_id into hm from halaqat where id = p_halaqa_id;
  elsif not exists (select 1 from mosques where id = p_mosque_id) then raise exception 'bad_input';
  end if;
  if p_id is null then
    if coalesce(length(p_password), 0) < 4 then raise exception 'bad_input'; end if;
    insert into users(name, username, pass_hash, role, mosque_id, halaqa_id)
    values (trim(p_name), trim(p_username), crypt(p_password, gen_salt('bf')), p_role,
            case when p_role = 'supervisor' then p_mosque_id else hm end,
            case when p_role = 'teacher' then p_halaqa_id end);
  else
    select * into t from users where id = p_id;
    if not found or t.role = 'admin' then raise exception 'not_found'; end if;
    if u.role = 'supervisor' and (t.role <> 'teacher' or t.mosque_id is distinct from u.mosque_id) then
      raise exception 'forbidden';
    end if;
    if coalesce(p_password, '') <> '' and length(p_password) < 4 then raise exception 'bad_input'; end if;
    update users set name = trim(p_name), username = trim(p_username),
           pass_hash = case when coalesce(p_password, '') <> '' then crypt(p_password, gen_salt('bf')) else pass_hash end,
           role = p_role,
           mosque_id = case when p_role = 'supervisor' then p_mosque_id else hm end,
           halaqa_id = case when p_role = 'teacher' then p_halaqa_id end
     where id = p_id;
  end if;
  return true;
exception when unique_violation then
  raise exception 'username_taken';
end $$;

-- ===== ٥) الطلاب =====
-- المعلم: إضافة فقط. المشرف والمدير: إضافة وتعديل ونقل وحذف.
create or replace function app_add_students(p_token uuid, p_halaqa_id uuid, p_names text[], p_phones text[]) returns integer
language plpgsql security definer set search_path = public, extensions as $$
declare u users; n int; hm uuid;
begin
  u := _auth(p_token);
  if not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  select mosque_id into hm from halaqat where id = p_halaqa_id;
  insert into students(name, halaqa_id, mosque_id, parent_phone)
    select left(trim(x), 120), p_halaqa_id, hm, nullif(left(trim(coalesce(p_phones[i::int], '')), 30), '')
      from unnest(p_names) with ordinality as nn(x, i) where trim(x) <> '' order by i limit 300;
  get diagnostics n = row_count;
  return n;
end $$;

create or replace function app_add_students(p_token uuid, p_halaqa_id uuid, p_names text[]) returns integer
language sql security definer set search_path = public, extensions as $$
  select app_add_students(p_token, p_halaqa_id, p_names, array[]::text[])
$$;

create or replace function app_save_student(p_token uuid, p_id uuid, p_name text, p_phone text) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; s students;
begin
  u := _auth(p_token);
  if u.role = 'teacher' then raise exception 'forbidden'; end if;
  select * into s from students where id = p_id;
  if not found then raise exception 'not_found'; end if;
  if not _student_visible(u, s) then raise exception 'forbidden'; end if;
  if coalesce(trim(p_name), '') = '' then raise exception 'bad_input'; end if;
  update students set name = left(trim(p_name), 120),
         parent_phone = case when p_phone is null then parent_phone else nullif(left(trim(p_phone), 30), '') end
   where id = p_id;
  return true;
end $$;

create or replace function app_save_student(p_token uuid, p_id uuid, p_name text) returns boolean
language sql security definer set search_path = public, extensions as $$
  select app_save_student(p_token, p_id, p_name, null)
$$;

create or replace function app_move_students(p_token uuid, p_ids uuid[], p_halaqa_id uuid) returns integer
language plpgsql security definer set search_path = public, extensions as $$
declare u users; hm uuid; n int;
begin
  u := _auth(p_token);
  if u.role = 'teacher' or not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  select mosque_id into hm from halaqat where id = p_halaqa_id;
  update students s set halaqa_id = p_halaqa_id, mosque_id = hm
   where s.id = any (p_ids) and _student_visible(u, s);
  get diagnostics n = row_count;
  return n;
end $$;

create or replace function app_delete(p_token uuid, p_kind text, p_id uuid) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; s students; t users;
begin
  u := _auth(p_token);
  if u.role = 'teacher' then raise exception 'forbidden'; end if;
  if p_kind = 'mosque' then
    if u.role <> 'admin' then raise exception 'forbidden'; end if;
    delete from mosques where id = p_id;
  elsif p_kind = 'halaqa' then
    if not _can_halaqa(u, p_id) then raise exception 'forbidden'; end if;
    delete from halaqat where id = p_id;
  elsif p_kind = 'student' then
    select * into s from students where id = p_id;
    if not found then return true; end if;
    if not _student_visible(u, s) then raise exception 'forbidden'; end if;
    delete from students where id = p_id;
  elsif p_kind = 'user' then
    select * into t from users where id = p_id;
    if not found then return true; end if;
    if t.role = 'admin' or t.id = u.id then raise exception 'forbidden'; end if;
    if u.role = 'supervisor' and (t.role <> 'teacher' or t.mosque_id is distinct from u.mosque_id) then
      raise exception 'forbidden';
    end if;
    delete from users where id = p_id;
  else
    raise exception 'bad_input';
  end if;
  return true;
end $$;

-- ===== ٦) التحضير =====
create or replace function app_mark_rest_absent(p_token uuid, p_halaqa_id uuid, p_day date) returns boolean
language plpgsql security definer set search_path = public, extensions as $$
declare u users; rest jsonb;
begin
  u := _auth(p_token);
  if not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  select coalesce(jsonb_object_agg(id::text, 'a'::text), '{}'::jsonb) into rest from students where halaqa_id = p_halaqa_id;
  if rest = '{}'::jsonb then return true; end if;
  insert into attendance(halaqa_id, day, marks) values (p_halaqa_id, p_day, rest)
  on conflict (halaqa_id, day) do update set marks = rest || attendance.marks;
  return true;
end $$;

-- ===== ٧) تصفير الشعلات (للمدير الرئيسي فقط) =====
create or replace function app_reset_flames(p_token uuid, p_scope text, p_id uuid, p_date date) returns integer
language plpgsql security definer set search_path = public, extensions as $$
declare u users; n int;
begin
  u := _auth(p_token);
  if u.role <> 'admin' then raise exception 'forbidden'; end if;
  if p_scope = 'student' then update students set flame_from = p_date where id = p_id;
  elsif p_scope = 'halaqa' then update students set flame_from = p_date where halaqa_id = p_id;
  elsif p_scope = 'mosque' then update students set flame_from = p_date where mosque_id = p_id;
  elsif p_scope = 'all' then update students set flame_from = p_date;
  else raise exception 'bad_input'; end if;
  get diagnostics n = row_count;
  return n;
end $$;

-- ===== ٨) صفحة ولي الأمر (بدون حساب، برقم الهاتف) =====
create or replace function app_parent_report(p_phone text) returns jsonb
language plpgsql security definer set search_path = public, extensions as $$
declare digits text := regexp_replace(coalesce(p_phone, ''), '\D', '', 'g');
        k text := right(regexp_replace(coalesce(p_phone, ''), '\D', '', 'g'), 8);
        ip text; f parent_fail; res jsonb;
begin
  if length(digits) < 8 then return jsonb_build_object('error', 'bad_input'); end if;
  begin
    ip := coalesce(nullif(trim(split_part(coalesce(current_setting('request.headers', true)::json ->> 'x-forwarded-for', ''), ',', 1)), ''), 'unknown');
  exception when others then ip := 'unknown';
  end;
  select * into f from parent_fail where ip_key = ip;
  if found and f.n >= 30 and f.last_at > now() - interval '15 minutes' then
    return jsonb_build_object('error', 'locked');
  end if;
  select jsonb_agg(jsonb_build_object(
           'id', s.id, 'name', s.name, 'flame_from', s.flame_from,
           'halaqa', (select h.name from halaqat h where h.id = s.halaqa_id),
           'mosque', (select m.name from mosques m where m.id = s.mosque_id),
           'history', coalesce((select jsonb_agg(jsonb_build_array(a.day, a.marks ->> (s.id::text)) order by a.day)
                                  from attendance a where (a.marks ->> (s.id::text)) is not null), '[]'::jsonb)
         ) order by s.seq)
    into res from students s where s.parent_key = k;
  if res is null then
    insert into parent_fail(ip_key, n, last_at) values (ip, 1, now())
      on conflict (ip_key) do update
        set n = case when parent_fail.last_at < now() - interval '15 minutes' then 1 else parent_fail.n + 1 end,
            last_at = now();
    return jsonb_build_object('error', 'not_found');
  end if;
  return jsonb_build_object('children', res);
end $$;

-- ===== ٩) الصلاحيات: الدوال العامة فقط =====
revoke all on all functions in schema public from public, anon, authenticated;
grant execute on function
  app_ping(), app_login(text, text), app_logout(uuid), app_load(uuid),
  app_save_mosque(uuid, uuid, text), app_save_halaqa(uuid, uuid, text, uuid),
  app_save_user(uuid, uuid, text, text, text, text, uuid, uuid),
  app_add_students(uuid, uuid, text[]), app_add_students(uuid, uuid, text[], text[]),
  app_save_student(uuid, uuid, text), app_save_student(uuid, uuid, text, text),
  app_move_students(uuid, uuid[], uuid),
  app_delete(uuid, text, uuid), app_mark(uuid, uuid, date, uuid, text),
  app_mark_all(uuid, uuid, date), app_mark_rest_absent(uuid, uuid, date),
  app_reset_flames(uuid, text, uuid, date), app_change_password(uuid, text, text),
  app_parent_report(text)
to anon, authenticated;
