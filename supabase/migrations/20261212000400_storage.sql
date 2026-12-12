-- Private storage buckets and owner-prefix storage.objects policies.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values
  (
    'brand-assets',
    'brand-assets',
    false,
    5242880,
    -- No SVG: it can carry script, and feature 009 (FR-003) refuses it.
    array['image/png', 'image/jpeg', 'image/webp']
  ),
  (
    'generated-images',
    'generated-images',
    false,
    10485760,
    array['image/png']
  )
on conflict (id) do update
set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

create policy storage_objects_select_own
  on storage.objects
  for select
  to authenticated
  using (
    bucket_id in ('brand-assets', 'generated-images')
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

create policy storage_objects_insert_own
  on storage.objects
  for insert
  to authenticated
  with check (
    bucket_id in ('brand-assets', 'generated-images')
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

create policy storage_objects_update_own
  on storage.objects
  for update
  to authenticated
  using (
    bucket_id in ('brand-assets', 'generated-images')
    and (storage.foldername(name))[1] = (select auth.uid())::text
  )
  with check (
    bucket_id in ('brand-assets', 'generated-images')
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

create policy storage_objects_delete_own
  on storage.objects
  for delete
  to authenticated
  using (
    bucket_id in ('brand-assets', 'generated-images')
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );
