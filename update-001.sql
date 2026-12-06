-- تحديث 1: ترتيب الطلاب حسب وقت الإضافة
-- الصق هذا الملف كاملًا في SQL Editor ثم Run

alter table students add column if not exists seq bigint generated always as identity;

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
