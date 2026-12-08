-- تحديث 003: إصلاح أرقام الجوال المنسوخة (رموز مخفية أو أرقام عربية/فارسية)
-- آمن للتشغيل أكثر من مرة.

create or replace function norm_phone(p text) returns text
language sql immutable as $$
  select regexp_replace(
           translate(coalesce(p, ''), '٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹０１２３４５６７８９', '012345678901234567890123456789'),
           '\D', '', 'g')
$$;

-- نظّف الأرقام المحفوظة (أرقام فقط)
update students set parent_phone = nullif(norm_phone(parent_phone), '')
 where parent_phone is not null and parent_phone <> norm_phone(parent_phone);

-- مفتاح البحث: آخر 8 أرقام بعد التنظيف
drop index if exists students_parent_key_idx;
alter table students drop column if exists parent_key;
alter table students add column parent_key text
  generated always as (right(norm_phone(parent_phone), 8)) stored;
create index if not exists students_parent_key_idx on students (parent_key);


-- ===== نفس التنظيف عند الحفظ والبحث =====
create or replace function app_add_students(p_token uuid, p_halaqa_id uuid, p_names text[], p_phones text[]) returns integer
language plpgsql security definer set search_path = public, extensions as $$
declare u users; n int; hm uuid;
begin
  u := _auth(p_token);
  if not _can_halaqa(u, p_halaqa_id) then raise exception 'forbidden'; end if;
  select mosque_id into hm from halaqat where id = p_halaqa_id;
  insert into students(name, halaqa_id, mosque_id, parent_phone)
    select left(trim(x), 120), p_halaqa_id, hm, nullif(left(norm_phone(p_phones[i::int]), 20), '')
      from unnest(p_names) with ordinality as nn(x, i) where trim(x) <> '' order by i limit 300;
  get diagnostics n = row_count;
  return n;
end $$;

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
         parent_phone = case when p_phone is null then parent_phone else nullif(left(norm_phone(p_phone), 20), '') end
   where id = p_id;
  return true;
end $$;

create or replace function app_parent_report(p_phone text) returns jsonb
language plpgsql security definer set search_path = public, extensions as $$
declare digits text := norm_phone(p_phone);
        k text := right(norm_phone(p_phone), 8);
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

revoke all on function norm_phone(text) from public, anon, authenticated;
grant execute on function app_add_students(uuid, uuid, text[], text[]), app_save_student(uuid, uuid, text, text),
  app_parent_report(text) to anon, authenticated;
